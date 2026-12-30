from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import delete, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AgentEvent, Mode, ResearchSession, Status
from app.schemas import (
    CreateSession,
    ErrorResponse,
    EventView,
    Health,
    PublicConfig,
    SessionView,
    UpdateSession,
)

router = APIRouter(
    prefix="/api/v1", responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}}
)
sessions = APIRouter(
    prefix="/research/sessions", tags=["sessions"], responses={404: {"model": ErrorResponse}}
)
Db = Annotated[Session, Depends(get_db)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=2**31 - 1)]


@router.get("/health", responses={503: {"model": ErrorResponse}})
def health(db: Db) -> Health:
    try:
        db.execute(select(ResearchSession.id).limit(1))
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Database unavailable. Check migrations.") from exc
    return Health()


@router.get("/config")
def config(request: Request) -> PublicConfig:
    settings = request.app.state.settings
    return PublicConfig(
        provider=settings.llm_provider,
        model="deterministic" if settings.llm_provider == "mock" else settings.llm_model,
        modes=list(Mode),
    )


def find_session(session_id: UUID, db: Db) -> ResearchSession:
    item = db.get(ResearchSession, session_id)
    if item is None:
        raise HTTPException(404, "Research session not found")
    return item


Existing = Annotated[ResearchSession, Depends(find_session)]


@sessions.post("", status_code=201, response_model=SessionView)
def create_session(payload: CreateSession, db: Db) -> ResearchSession:
    item = ResearchSession(**payload.model_dump())
    db.add(item)
    db.commit()
    return item


@sessions.get("", response_model=list[SessionView])
def list_sessions(db: Db, limit: Limit = 50, offset: Offset = 0) -> list[ResearchSession]:
    query = select(ResearchSession).order_by(
        ResearchSession.created_at.desc(), ResearchSession.id.desc()
    )
    return list(db.scalars(query.limit(limit).offset(offset)))


@sessions.get("/{session_id}", response_model=SessionView)
def read_session(item: Existing) -> ResearchSession:
    return item


@sessions.patch(
    "/{session_id}", response_model=SessionView, responses={409: {"model": ErrorResponse}}
)
def update_session(item: Existing, payload: UpdateSession, db: Db) -> ResearchSession:
    if item.status != Status.pending:
        raise HTTPException(409, "Only pending sessions can be edited")
    result = db.execute(
        update(ResearchSession)
        .where(ResearchSession.id == item.id, ResearchSession.status == Status.pending)
        .values(**payload.model_dump(exclude_unset=True))
    )
    if result.rowcount != 1:
        raise HTTPException(409, "Only pending sessions can be edited")
    db.commit()
    db.refresh(item)
    return item


@sessions.delete("/{session_id}", status_code=204)
def delete_session(item: Existing, db: Db, request: Request) -> Response:
    index = request.app.state.index
    with index.lock:
        result = db.execute(
            delete(ResearchSession).where(
                ResearchSession.id == item.id, ResearchSession.status != Status.running
            )
        )
        if result.rowcount != 1:
            raise HTTPException(409, "Cancel active research before deleting it")
        index.delete("session_id", item.id)
        db.commit()
    return Response(status_code=204)


@sessions.get("/{session_id}/events", response_model=list[EventView])
def list_events(item: Existing, db: Db, limit: Limit = 50, offset: Offset = 0) -> list[AgentEvent]:
    query = (
        select(AgentEvent)
        .where(AgentEvent.session_id == item.id)
        .order_by(AgentEvent.created_at, AgentEvent.id)
    )
    return list(db.scalars(query.limit(limit).offset(offset)))
