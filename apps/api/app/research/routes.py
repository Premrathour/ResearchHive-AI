import asyncio
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import field_validator
from sqlalchemy import literal_column, select, update
from sqlalchemy.orm import Session

from app.models import (
    AgentEvent,
    Claim,
    Document,
    DocumentStatus,
    Evidence,
    Report,
    ResearchSession,
    Source,
    Stance,
    Status,
    Verdict,
    utc_now,
)
from app.rag.schemas import SourceView
from app.research.graph import Runner
from app.research.state import Selection, initial_state
from app.research.store import event, stop
from app.routes import Db, Existing, find_session
from app.schemas import EventView, Record, SessionView

router = APIRouter(prefix="/api/v1/research/sessions/{session_id}", tags=["execution"])


class TaskView(Record):
    status: Status
    description: str


class ExecutionView(SessionView):
    execution: dict
    started_at: datetime | None
    finished_at: datetime | None
    partial: bool
    tasks: list[TaskView]

    @field_validator("started_at", "finished_at")
    @classmethod
    def utc_timestamps(cls, value: datetime | None) -> datetime | None:
        return Record.in_utc(value) if value else None


class ClaimView(Record):
    text: str
    verdict: Verdict


class MappingView(Record):
    source_id: UUID
    claim_id: UUID
    chunk_id: UUID | None
    page_number: int | None
    quote: str
    citation: str | None
    stance: Stance


class ReportView(Record):
    markdown: str


class CollectedSource(SourceView):
    document_id: UUID | None


@router.post("/start", status_code=202, response_model=SessionView)
async def start(selection: Selection, item: Existing, db: Db, request: Request) -> ResearchSession:
    runner: Runner = request.app.state.runner
    settings = request.app.state.settings
    budget = settings.deep_budget if item.mode == "deep" else settings.quick_budget
    if item.status != Status.pending or item.id in runner.active:
        raise HTTPException(409, "Only pending sessions can start")
    if len(runner.active) >= settings.research_max_runs:
        raise HTTPException(429, "Research capacity reached. Try again shortly.")
    if settings.llm_provider == "openai":
        raise HTTPException(409, "Research execution requires local Ollama or explicit mock mode")
    if settings.offline_mode and selection.source_types != ["pdf"]:
        raise HTTPException(409, "Offline mode allows only selected PDFs")
    if len(selection.document_ids) > budget.sources:
        raise HTTPException(422, f"Select at most {budget.sources} documents")
    if settings.llm_context_tokens - settings.llm_max_tokens < 1536:
        raise HTTPException(409, "Reserve at least 1536 context tokens for instructions and data")
    runtime = f"{settings.llm_provider} / {settings.embedding_provider} embeddings"
    if settings.llm_provider == "ollama":
        runtime = f"{settings.llm_model} · {runtime}"
    for kind, provider in (
        ("web", settings.web_provider),
        ("academic", settings.academic_provider),
    ):
        if kind in selection.source_types:
            runtime += f" · {kind} via {provider}"
    details = {
        **selection.model_dump(mode="json"),
        "runtime": runtime,
        "iteration": 0,
        "budget": budget.model_dump(),
        "warnings": [],
    }
    result = db.execute(
        update(ResearchSession)
        .where(
            ResearchSession.id == item.id,
            ResearchSession.status == Status.pending,
            ResearchSession.updated_at == item.updated_at,
        )
        .values(status=Status.running, started_at=utc_now(), execution=details)
    )
    if result.rowcount != 1:
        raise HTTPException(409, "Session changed. Refresh before starting.")
    docs = list(db.scalars(select(Document).where(Document.id.in_(selection.document_ids))))
    if len(docs) != len(selection.document_ids):
        raise HTTPException(404, "Selected document not found")
    if any(doc.status != DocumentStatus.ready for doc in docs):
        raise HTTPException(409, "Select documents with searchable text")
    event(db, item.id, "supervisor", "research_started", "Research started.")
    db.commit()
    runner.launch(initial_state(item.id, item.question, item.mode, selection, budget))
    return item


@router.post("/cancel", response_model=SessionView)
async def cancel(item: Existing, db: Db, request: Request) -> ResearchSession:
    db.refresh(item)
    if item.status != Status.running:
        raise HTTPException(409, "Only running sessions can be cancelled")
    stop(db, item, Status.cancelled, "Cancelled by user.")
    db.commit()
    task = request.app.state.runner.active.get(item.id)
    if task:
        task.cancel()
    return item


@router.get("/status", response_model=ExecutionView)
def status(item: Existing, request: Request) -> ExecutionView:
    view = ExecutionView.model_validate(item)
    if item.status == Status.pending:
        cfg = request.app.state.settings
        view.execution = {
            "offline": cfg.offline_mode,
            "runtime": f"{cfg.llm_provider} / {cfg.embedding_provider} embeddings",
        }
    return view


@router.get("/sources", response_model=list[CollectedSource])
def sources(item: Existing, db: Db) -> list[Source]:
    return list(
        db.scalars(select(Source).where(Source.session_id == item.id).order_by(Source.created_at))
    )


@router.get("/claims", response_model=list[ClaimView])
def claims(item: Existing) -> list[Claim]:
    return item.claims


@router.get("/evidence", response_model=list[MappingView])
def mappings(item: Existing, db: Db) -> list[Evidence]:
    return list(
        db.scalars(
            select(Evidence).where(Evidence.session_id == item.id).order_by(Evidence.created_at)
        )
    )


@router.get("/report", response_model=ReportView)
def report(item: Existing) -> Report:
    if not item.report:
        raise HTTPException(404, "No report is available")
    return item.report


@router.get("/events/stream", response_class=StreamingResponse)
async def stream(
    session_id: UUID, request: Request, last_event_id: Annotated[UUID | None, Header()] = None
) -> StreamingResponse:
    engine = request.app.state.engine
    # The UUID is the public cursor. SQLite rowid gives insertion order even on a timestamp tie.
    rowid = literal_column("agent_events.rowid")
    base = select(AgentEvent, rowid).where(AgentEvent.session_id == session_id)
    cursor = 0
    with Session(engine) as db:
        find_session(session_id, db)
        if last_event_id:
            row = db.execute(base.where(AgentEvent.id == last_event_id)).first()
            if not row:
                raise HTTPException(404, "Unknown event cursor")
            cursor = row[1]

    async def feed(after: int) -> AsyncIterator[str]:
        ticks = 0
        while not await request.is_disconnected():
            with Session(engine) as db:
                current = db.scalar(
                    select(ResearchSession.status).where(ResearchSession.id == session_id)
                )
                rows = db.execute(base.where(rowid > after).order_by(rowid)).all()
            for record, sequence in rows:
                after = sequence
                payload = EventView.model_validate(record).model_dump_json()
                yield f"id: {record.id}\ndata: {payload}\n\n"
            if current != Status.running:
                return
            if ticks % 40 == 0:
                yield ": keep-alive\n\n"
            ticks += 1
            await asyncio.sleep(0.25)

    return StreamingResponse(
        feed(cursor),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store, no-transform"},
    )
