"""Fan out only to selected tools. A single join admits and ranks the round's results."""

import asyncio
from itertools import zip_longest
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import ResearchSession, Status
from app.rag.chunks import clean
from app.rag.index import VectorIndex
from app.rag.providers import SearchProviders
from app.rag.schemas import Kind, Passage, RetrievalInput
from app.rag.search import Hit, deduplicate
from app.rag.service import link_passages, retrieve, save_sources
from app.research.state import ResearchState, unique
from app.research.store import Ledger


class Retrieval:
    def __init__(self, ledger: Ledger, index: VectorIndex, providers: SearchProviders):
        self.ledger = ledger
        self.index = index
        self.providers = providers
        self.hits: dict[str, Hit] = {}
        self.pdf: dict[str, Passage] = {}
        self.pool: dict[int, Passage] = {}

    def documents(self, state: ResearchState, query: str) -> list[Passage]:
        params = RetrievalInput(
            query=query,
            source_types=["pdf"],
            document_ids=state["document_ids"],
            top_k=state["budget"].chunks,
        )
        with Session(self.ledger.engine) as db:
            return retrieve(db, self.index, params, None).evidence

    async def branch(self, state: ResearchState, kind: Kind) -> dict:
        refs: list[str] = []
        warnings = []
        for task in state["tasks"]:
            if task.kind != kind:
                continue
            if kind == "pdf":
                for p in await asyncio.to_thread(self.documents, state, task.query):
                    key = str(p.chunk_id)
                    if key not in self.pdf or self.pdf[key].similarity < p.similarity:
                        self.pdf[key] = p
                    refs.append(key)
            else:
                hits, statuses = await self.providers.gather(
                    task.query,
                    [kind],
                    min(self.index.settings.search_max_results, state["budget"].sources),
                )
                for name, status in statuses.items():
                    if status not in {"ok", "mock"}:
                        warnings.append(f"{name} search unavailable.")
                for hit in hits:
                    if hit.source_type == kind and (ids := hit.identities()):
                        key = kind + ":" + ids[0]
                        self.hits.setdefault(key, hit)
                        refs.append(key)
        return {"retrieved": {kind: unique([], refs)}, "warnings": warnings}

    def admit(self, state: ResearchState, slots: int) -> list[UUID]:
        groups = [state["retrieved"].get(k, []) for k in ("web", "academic")]
        hits = deduplicate(self.hits[key] for rank in zip_longest(*groups) for key in rank if key)
        if not hits or not slots:
            return []
        with self.index.lock, Session(self.ledger.engine, expire_on_commit=False) as db:
            if db.get_one(ResearchSession, self.ledger.id).status != Status.running:
                return []
            rows = save_sources(db, self.index, self.ledger.id, hits[:slots])
            return [row.id for row in rows]

    def rank(self, state: ResearchState, ids: list[UUID]) -> list[Passage]:
        with Session(self.ledger.engine) as db:
            passages = []
            for query in dict.fromkeys(t.query for t in state["tasks"] if t.kind != "pdf"):
                params = RetrievalInput(
                    query=query, source_types=["web", "academic"], top_k=state["budget"].chunks
                )
                passages.extend(
                    retrieve(db, self.index, params, self.ledger.id, source_ids=ids).evidence
                )
            return passages

    async def aggregate(self, state: ResearchState) -> dict:
        budget = state["budget"]
        pdf = [self.pdf[key] for key in state["retrieved"].get("pdf", [])]
        warnings = []
        with Session(self.ledger.engine) as db:
            if pdf:
                link_passages(db, self.ledger.id, pdf)
        sources = unique(state["sources"], [p.source_id for p in pdf])
        online = []
        if "web" in state["source_types"] or "academic" in state["source_types"]:
            # Leave room for explicitly selected PDFs in later rounds.
            reserved = len(
                set(state["document_ids"])
                - {p.document_id for p in pdf}
                - {p.document_id for p in self.pool.values()}
            )
            ids = await asyncio.to_thread(
                self.admit, state, max(0, budget.sources - len(sources) - reserved)
            )
            # Even if indexing fails, immutable source rows consume this run's budget.
            sources = unique(sources, ids)
            if ids:
                try:
                    online = await asyncio.to_thread(self.rank, state, ids)
                except Exception:
                    warnings.append("Online excerpts could not be indexed.")
        seen = {clean(p.text).casefold() for p in self.pool.values()}
        before = len(self.pool)
        for p in sorted(pdf + online, key=lambda p: (-p.similarity, str(p.chunk_id))):
            key = clean(p.text).casefold()
            if key and key not in seen and len(self.pool) < budget.chunks:
                self.pool[len(self.pool) + 1] = p
                seen.add(key)
        self.ledger.emit("supervisor", "sources_retrieved", f"{len(sources)} distinct sources.")
        self.ledger.emit("supervisor", "evidence_retrieved", f"{len(self.pool)} passages selected.")
        return {
            "sources": sources,
            "evidence": {n: p.chunk_id for n, p in self.pool.items()},
            "warnings": warnings,
            "new_evidence": len(self.pool) - before,
        }
