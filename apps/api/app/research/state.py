"""Graph channels contain identifiers, never PDF blobs or full source excerpts."""

from typing import Annotated, Literal, TypedDict
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.config import Budget
from app.models import Mode, Status, Verdict
from app.rag.schemas import Kind

Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Ref = Annotated[int, Field(strict=True, ge=1, le=24)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Selection(Strict):
    source_types: list[Kind] = Field(min_length=1, max_length=3)
    document_ids: list[UUID] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def valid_scope(self) -> "Selection":
        if ("pdf" in self.source_types) != bool(self.document_ids):
            raise ValueError("Select PDF and at least one document together")
        if len(set(self.source_types)) != len(self.source_types) or len(
            set(self.document_ids)
        ) != len(self.document_ids):
            raise ValueError("Duplicate selection")
        return self


class Objective(Strict):
    objective: Short
    query: Short
    sources: list[Kind] = Field(default_factory=list, max_length=3)


class Plan(Strict):
    tasks: list[Objective] = Field(min_length=1, max_length=6)


class Candidate(Strict):
    text: Short
    evidence: list[Ref] = Field(min_length=1, max_length=3)


class Analysis(Strict):
    claims: list[Candidate] = Field(max_length=3)
    gap: Short | None = None


class Assessment(Strict):
    supports: list[Ref] = Field(max_length=3)
    contradicts: list[Ref] = Field(max_length=3)

    @model_validator(mode="after")
    def distinct(self) -> "Assessment":
        ids = self.supports + self.contradicts
        if len(set(ids)) != len(ids):
            raise ValueError("Conflicting or duplicate evidence assignments")
        return self


class Finding(Strict):
    text: str
    verdict: Literal[Verdict.supported, Verdict.contradicted, Verdict.insufficient_evidence]
    assessment: Assessment


class Task(Strict):
    id: UUID
    kind: Kind
    query: str
    objective: str


def unique(left: list, right: list) -> list:
    return list(dict.fromkeys([*left, *right]))


def merge(left: dict, right: dict) -> dict:
    return left | right


class ResearchState(TypedDict):
    session_id: UUID
    question: str
    mode: Mode
    source_types: list[Kind]
    document_ids: list[UUID]
    budget: Budget
    objectives: list[Objective]
    tasks: list[Task]
    queries: list[str]
    # Parallel branches write distinct keys, one per selected kind.
    retrieved: Annotated[dict[Kind, list[str]], merge]
    sources: list[UUID]
    evidence: dict[int, UUID]
    new_evidence: int
    candidates: list[Candidate]
    verified: list[Finding]
    contradicted: list[Finding]
    insufficient: list[Finding]
    contradictions: dict[str, list[int]]
    gaps: list[str]
    iteration: int
    route: Literal["planner", "retrieve", "report"]
    agent_statuses: Annotated[dict[str, Status], merge]
    errors: Annotated[list[str], unique]
    warnings: Annotated[list[str], unique]
    final_report: str
    status: Status


def initial_state(
    session_id: UUID, question: str, mode: Mode, selection: Selection, budget: Budget
) -> ResearchState:
    return ResearchState(
        session_id=session_id,
        question=question,
        mode=mode,
        source_types=selection.source_types,
        document_ids=selection.document_ids,
        budget=budget,
        objectives=[],
        tasks=[],
        queries=[],
        retrieved={},
        sources=[],
        evidence={},
        new_evidence=0,
        candidates=[],
        verified=[],
        contradicted=[],
        insufficient=[],
        contradictions={},
        gaps=[],
        iteration=0,
        route="planner",
        agent_statuses={},
        errors=[],
        warnings=[],
        final_report="",
        status=Status.running,
    )
