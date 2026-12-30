"""Structured planning, evidence analysis and claim-level semantic checks."""

import re
from uuid import uuid4

from app.llm.base import ProviderError
from app.models import Verdict
from app.research.inference import Inference, batches
from app.research.retrieval import Retrieval
from app.research.state import (
    Analysis,
    Assessment,
    Finding,
    Objective,
    Plan,
    ResearchState,
    Task,
    unique,
)
from app.research.store import Ledger


def schedule(state: ResearchState, objectives: list[Objective]) -> list[Task]:
    tasks = []
    for kind in state["source_types"]:
        # Cover every user-selected branch, but only send the most relevant tasks to it.
        selected = [obj for obj in objectives if not obj.sources or kind in obj.sources]
        for obj in selected or objectives[:1]:
            tasks.append(Task(id=uuid4(), kind=kind, objective=obj.objective, query=obj.query))
    return tasks


def next_round(state: ResearchState) -> Objective | None:
    """Never send model output derived from private passages into network queries."""
    if not state["objectives"] or state["iteration"] >= state["budget"].additional:
        return None
    if state["iteration"] and not state["new_evidence"]:
        return None
    if len(state["evidence"]) >= state["budget"].chunks:
        return None
    if len(state["sources"]) >= state["budget"].sources and "pdf" not in state["source_types"]:
        return None
    if state["contradicted"]:
        target = "conflicting findings replication"
    elif state["insufficient"] or state["gaps"]:
        target = "independent supporting evidence"
    elif not state["verified"]:
        target = "primary data results"
    else:
        return None
    # Match a gap to the closest initial objective. The outbound vocabulary remains
    # restricted to the original plan and fixed refinements, even in mixed PDF runs.
    gaps = [*state["gaps"], *state["contradictions"], *(f.text for f in state["insufficient"])]
    keywords = set(" ".join(gaps).casefold().split())
    base = max(
        state["objectives"],
        key=lambda obj: len(keywords.intersection(obj.objective.casefold().split())),
    )
    if state["iteration"]:
        target = {
            "conflicting findings replication": "systematic review disagreement",
            "independent supporting evidence": "validation methods measurements",
            "primary data results": "field study observations",
        }[target]
    query = f"{base.query[:190]} {target}"
    if query.casefold() in {q.casefold() for q in state["queries"]}:
        return None
    return Objective(objective=target, query=query)


class Agents:
    def __init__(self, ledger: Ledger, retrieval: Retrieval, llm: Inference):
        self.ledger = ledger
        self.pool = retrieval.pool
        self.llm = llm
        self.finished_checks: list[Finding] = []

    async def planner(self, state: ResearchState) -> dict:
        cap = state["budget"].objectives
        plan = await self.llm.ask(
            Plan,
            f"Plan 1 to {cap} focused search tasks for the selected sources. "
            "Choose relevant sources only from source_types. "
            'Shape {"tasks":[{"objective":"short goal","query":"keywords","sources":[]}]}.',
            question=state["question"],
            source_types=state["source_types"],
        )
        objectives = []
        seen = set()
        for task in plan.tasks[:cap]:
            if task.query.casefold() not in seen:
                seen.add(task.query.casefold())
                objectives.append(task)
        tasks = schedule(state, objectives)
        self.ledger.plan(tasks, 0)
        return {"objectives": objectives, "queries": [o.query for o in objectives], "tasks": tasks}

    async def analysis(self, state: ResearchState) -> dict:
        candidates = []
        seen = set()
        gaps = []
        warnings = []
        for ids in batches(list(state["evidence"])):
            try:
                result = await self.llm.ask(
                    Analysis,
                    "Extract up to 3 atomic facts relevant to the question. Use only supplied "
                    'integer passage ids. Shape {"claims":[{"text":"fact","evidence":[1]}],'
                    '"gap":null}. Empty list if irrelevant. A gap is an unanswered question.',
                    question=state["question"],
                    passages={n: self.pool[n] for n in ids},
                )
            except ProviderError as exc:
                warnings.append(f"Analysis unavailable ({exc.code}).")
                continue
            if result.gap:
                gaps.append(result.gap)
            for c in result.claims:
                if not set(c.evidence) <= set(ids) or re.search(r"\[.*?\]|https?://", c.text, re.I):
                    warnings.append("Rejected a claim with an invalid reference.")
                    continue
                key = c.text.casefold()
                if key not in seen and len(candidates) < state["budget"].chunks:
                    candidates.append(c)
                    seen.add(key)
        self.ledger.emit("analysis", "claims_extracted", f"{len(candidates)} candidate claims.")
        return {"candidates": candidates, "warnings": warnings, "gaps": unique([], gaps)}

    async def verification(self, state: ResearchState) -> dict:
        self.finished_checks = []
        results = {v: [] for v in Verdict}
        conflicts = {}
        warnings = []
        for candidate in state["candidates"]:
            yes = []
            no = []
            # Check other selected passages too, including evidence from other batches.
            order = unique(candidate.evidence, list(state["evidence"]))
            for ids in batches(order):
                try:
                    assessment = await self.llm.ask(
                        Assessment,
                        'Assess this one claim. Return {"supports":[],"contradicts":[]} with '
                        "integer passage ids. Include only direct support or direct conflict. "
                        "Omit unrelated or uncertain passages. No knowledge outside passages.",
                        claim=candidate.text,
                        passages={n: self.pool[n] for n in ids},
                    )
                    if not set(assessment.supports + assessment.contradicts) <= set(ids):
                        raise ProviderError("unknown_evidence")
                    yes.extend(assessment.supports)
                    no.extend(assessment.contradicts)
                except ProviderError as exc:
                    warnings.append(f"Incomplete verification ({exc.code}).")
                    yes = []
                    break
            votes = Assessment(supports=yes[:3], contradicts=no[:3])
            if no:
                verdict = Verdict.contradicted
                conflicts[candidate.text] = votes.contradicts
            else:
                verdict = Verdict.supported if yes else Verdict.insufficient_evidence
            finding = Finding(text=candidate.text, verdict=verdict, assessment=votes)
            results[verdict].append(finding)
            self.finished_checks.append(finding)
        self.ledger.emit(
            "verification",
            "verification_completed",
            f"{len(results[Verdict.supported])} supported, {len(conflicts)} contradicted, "
            f"{len(results[Verdict.insufficient_evidence])} insufficient.",
        )
        return {
            "verified": results[Verdict.supported],
            "contradicted": results[Verdict.contradicted],
            "insufficient": results[Verdict.insufficient_evidence],
            "contradictions": conflicts,
            "warnings": warnings,
        }
