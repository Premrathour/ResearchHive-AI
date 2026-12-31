"""Exercise production parsers, encoders, retrieval, agent checks and graph in isolation."""

import asyncio
import re
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid4, uuid5

from fastapi import UploadFile
from pydantic import Field
from sqlalchemy.orm import Session
from starlette.datastructures import Headers

from app.config import Budget, Settings
from app.database import create_db
from app.llm.base import ProviderError
from app.llm.mock import MockProvider
from app.models import Base, Mode, ResearchSession, Status
from app.profiling import current, timed
from app.rag.chunks import clean
from app.rag.documents import parse_pdf, read_pdf
from app.rag.index import VectorIndex
from app.rag.providers import SearchProviders
from app.rag.schemas import Passage, RetrievalInput
from app.rag.search import Hit
from app.rag.service import retrieve
from app.research.graph import Workflow
from app.research.inference import Inference
from app.research.retrieval import Retrieval
from app.research.state import Analysis, Candidate, Selection, Short, Strict, initial_state
from app.research.store import Ledger

from . import metrics
from .dataset import Case, Dataset, pdf


class Direct(Strict):
    findings: list[Short] = Field(max_length=3)


def tokens(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold()))


def settings(root: Path, mode: str) -> Settings:
    # Pin values even when the workstation has a different application .env.
    return Settings(
        _env_file=None,
        database_url=f"sqlite:///{root / 'eval.db'}",
        qdrant_path=root / "vectors",
        offline_mode=True,
        web_provider="mock",
        academic_provider="mock",
        llm_provider="mock" if mode == "mock" else "ollama",
        embedding_provider="mock" if mode == "mock" else "bge",
        llm_model="qwen2.5:3b",
        llm_context_tokens=4096,
        llm_max_tokens=512,
        llm_concurrency=1,
        embedding_device="cpu",
        embedding_batch_size=16,
        chunk_size=512,
        chunk_overlap=64,
        min_similarity=0.2,
        quick_budget=Budget(objectives=1, sources=6, chunks=3, additional=1),
        llm_max_retries=1,
        llm_timeout_seconds=90,
        log_level="WARNING",
    )


class Lab:
    def __init__(self, cfg: Settings, data: Dataset):
        self.cfg = cfg
        self.data = data
        self.engine = create_db(cfg.database_url)
        self.index = VectorIndex(cfg)
        self.llm = Inference(cfg, asyncio.Semaphore(1))
        self.providers = SearchProviders(cfg)
        self.ids: list[UUID] = []
        self.lexical = {key: tokens(text) for key, text in data.pages.items()}

    def prepare(self, index: bool = True) -> None:
        Base.metadata.create_all(self.engine)
        with Session(self.engine) as db, db.begin():
            for name, pages in self.data.documents.items():
                upload = UploadFile(
                    BytesIO(pdf(name, pages)),
                    filename=name + ".pdf",
                    headers=Headers({"content-type": "application/pdf"}),
                )
                doc = parse_pdf(*read_pdf(upload, self.cfg), self.cfg)
                if [clean(s) for s in doc.pages] != pages:
                    raise ValueError("Fixture PDF extraction changed")
                db.add(doc)
                db.flush()
                if index:
                    self.index.ensure(doc)
                self.ids.append(doc.id)

    def close(self) -> None:
        self.index.close()
        self.engine.dispose()

    def search(self, question: str, k: int, threshold: float) -> list[Passage]:
        params = RetrievalInput(
            query=question,
            source_types=["pdf"],
            document_ids=self.ids,
            top_k=k,
            min_similarity=threshold,
        )
        with Session(self.engine) as db:
            return retrieve(db, self.index, params, None).evidence

    def rank(self, case: Case, method: str, k: int) -> list[str]:
        if method == "keyword":
            words = tokens(case.question)
            return sorted(self.lexical, key=lambda key: (-len(words & self.lexical[key]), key))[:k]
        return [locator(p) for p in self.search(case.question, k, -1)]

    def workflow(self, case: Case, combined: bool = False) -> Workflow:
        sid = uuid4()
        with Session(self.engine) as db, db.begin():
            db.add(
                ResearchSession(
                    id=sid,
                    question=case.question,
                    status=Status.running,
                    execution={
                        "runtime": f"{self.cfg.llm_provider} / {self.cfg.embedding_provider}"
                    },
                )
            )
        ledger = Ledger(self.engine, sid)
        kinds = ["pdf"]
        providers = self.providers
        if combined:
            # Explicitly isolated fixture-only exercise, excluded from the quality comparison.
            providers = SearchProviders(self.cfg.model_copy(update={"offline_mode": False}))
            kinds += ["web", "academic"]
            providers.mock.fixtures = tuple(
                Hit(
                    title=kind,
                    url=f"https://example.org/{kind}",
                    source_type=kind,
                    provider="mock",
                    excerpt=f"Alder station solar {kind} survey.",
                )
                for kind in ("web", "academic")
            )
        state = initial_state(
            sid,
            case.question,
            Mode.quick,
            Selection(source_types=kinds, document_ids=self.ids),
            self.cfg.quick_budget,
        )
        return Workflow(state, ledger, Retrieval(ledger, self.index, providers), self.llm)

    async def verify(self, case: Case) -> dict:
        flow = self.workflow(case)
        state = flow.snapshot
        for n, ref in enumerate(case.verification_evidence, 1):
            doc, page = ref.split(":")
            uid = self.ids[list(self.data.documents).index(doc)]
            flow.tools.pool[n] = Passage(
                source_id=uid,
                document_id=uid,
                session_id=None,
                source_type="pdf",
                title=doc,
                url=None,
                provider="fixture",
                retrieved_at=datetime.now(UTC),
                details={},
                page_number=int(page),
                chunk_index=0,
                chunk_id=uuid5(uid, ref),
                text=self.data.pages[ref],
                similarity=0,
            )
        state["evidence"] = {n: p.chunk_id for n, p in flow.tools.pool.items()}
        state["candidates"] = [Candidate(text=case.claim, evidence=list(state["evidence"]))]
        with timed("verification"):
            result = await flow.agents.verification(state)
        if result["warnings"]:
            raise ProviderError("verification_incomplete")
        check = flow.agents.finished_checks[0]
        return {"prediction": check.verdict, "votes": check.assessment.model_dump()}

    async def direct(self, case: Case) -> dict:
        provider = self.llm.provider
        if isinstance(provider, MockProvider):
            provider = MockProvider({"findings": []})
        prompt = (
            "Answer from memory. Return JSON findings as a list of up to three short "
            "atomic statements. If unknown return an empty list. Question: " + case.question
        )
        if profile := current.get():
            profile.calls += 1
        response = await provider.generate_json(prompt, Direct)
        claims = [{"text": t, "refs": []} for t in response.output.findings]
        return {
            "claims": claims,
            **metrics.answer(case, claims, self.data.pages),
            "sources": 0,
            "evidence": 0,
            "iterations": 0,
        }

    async def single(self, case: Case) -> dict:
        with timed("pdf"):
            rows = self.search(case.question, self.cfg.quick_budget.chunks, self.cfg.min_similarity)
        pool = dict(enumerate(rows, 1))
        with timed("analysis"):
            result = await self.llm.ask(
                Analysis,
                'Answer with up to three relevant facts. Shape {"claims":[{"text":"fact",'
                '"evidence":[1]}],"gap":null}. Use only provided passage IDs. Return empty '
                "claims if insufficient.",
                question=case.question,
                passages=pool,
            )
        claims = [
            {"text": c.text, "refs": [locator(pool[n]) for n in c.evidence if n in pool]}
            for c in result.claims
        ]
        refs = [n for c in result.claims for n in c.evidence]
        invalid = sum(n not in pool for n in refs)
        return {
            "claims": claims,
            **metrics.answer(case, claims, self.data.pages),
            "references": len(refs),
            "invalid": invalid,
            "validity": metrics.ratio(len(refs) - invalid, len(refs)),
            "sources": len({p.document_id for p in rows}),
            "evidence": len(rows),
            "iterations": 0,
        }

    async def graph(self, case: Case, combined: bool = False) -> dict:
        flow = self.workflow(case, combined)
        state = await flow.run()
        with Session(self.engine) as db:
            item = db.get_one(ResearchSession, state["session_id"])
            sources = {s.id: s for s in item.sources}
            registry = {
                f"E{n}": {
                    "source_id": p.source_id
                    if (
                        p.source_id in sources and sources[p.source_id].document_id == p.document_id
                    )
                    else None,
                    "pdf": p.source_type == "pdf",
                    "page_number": p.page_number,
                    "chunk_id": p.chunk_id,
                    "quote": p.text,
                    "ref": locator(p),
                }
                for n, p in flow.tools.pool.items()
            }
            links = [
                {
                    key: getattr(e, key)
                    for key in (
                        "citation",
                        "source_id",
                        "claim_id",
                        "quote",
                        "page_number",
                        "chunk_id",
                        "stance",
                    )
                }
                for c in item.claims
                for e in c.evidence
            ]
            check = metrics.audit(
                item.report.markdown, {c.id: c.verdict for c in item.claims}, links, registry
            )
            claims = [
                {
                    "text": c.text,
                    "refs": [
                        registry[e.citation]["ref"]
                        for e in c.evidence
                        if e.citation in check["valid_tags"] and e.stance == "supports"
                    ],
                }
                for c in item.claims
                if c.verdict == "supported"
            ]
            conflicts = [c.text for c in item.claims if c.verdict == "contradicted"]
            return {
                "claims": claims,
                "conflicts": conflicts,
                **metrics.answer(
                    case,
                    claims,
                    self.data.pages,
                    any(metrics.normalized(t) == metrics.normalized(case.claim) for t in conflicts),
                ),
                **check,
                "sources": len(sources),
                "evidence": len(registry),
                "iterations": state["iteration"],
                "partial": item.partial,
                "warnings": item.execution["warnings"],
                "review": [
                    {
                        "text": c.text,
                        "verdict": c.verdict,
                        "pages": [
                            registry[e.citation]["ref"]
                            for e in c.evidence
                            if e.citation in registry
                        ],
                    }
                    for c in item.claims
                ],
            }


def locator(p: Passage) -> str:
    return f"{p.title}:{p.page_number}"
