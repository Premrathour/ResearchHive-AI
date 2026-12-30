from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Mode(StrEnum):
    quick = "quick"
    deep = "deep"


class Status(StrEnum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class Verdict(StrEnum):
    unverified = "unverified"
    supported = "supported"
    contradicted = "contradicted"
    disputed = "disputed"
    insufficient_evidence = "insufficient_evidence"


class Stance(StrEnum):
    supports = "supports"
    contradicts = "contradicts"


def utc_now() -> datetime:
    # SQLite stores naive datetimes. All timestamps are UTC.
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    type_annotation_map = {StrEnum: Enum(StrEnum, native_enum=False, create_constraint=True)}
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now)


class SessionChild:
    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("research_sessions.id", ondelete="CASCADE"), index=True
    )


class ResearchSession(Base):
    __tablename__ = "research_sessions"
    __table_args__ = (
        Index("ix_sessions_created", "created_at", "id"),
        CheckConstraint("length(trim(question)) BETWEEN 1 AND 2000", name="question_length"),
    )
    question: Mapped[str] = mapped_column(Text)
    mode: Mapped[Mode] = mapped_column(default=Mode.quick)
    status: Mapped[Status] = mapped_column(default=Status.pending, index=True)
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
    partial: Mapped[bool] = mapped_column(server_default="0")
    execution: Mapped[dict] = mapped_column(JSON, server_default="{}")
    tasks: Mapped[list["ResearchTask"]] = relationship(cascade="all, delete", passive_deletes=True)
    sources: Mapped[list["Source"]] = relationship(cascade="all, delete", passive_deletes=True)
    claims: Mapped[list["Claim"]] = relationship(cascade="all, delete", passive_deletes=True)
    report: Mapped["Report | None"] = relationship(cascade="all, delete", passive_deletes=True)
    events: Mapped[list["AgentEvent"]] = relationship(cascade="all, delete", passive_deletes=True)


class ResearchTask(SessionChild, Base):
    __tablename__ = "research_tasks"
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[Status] = mapped_column(default=Status.pending, index=True)


class Source(SessionChild, Base):
    __tablename__ = "sources"
    __table_args__ = (UniqueConstraint("session_id", "id"),)
    title: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    content: Mapped[str | None] = mapped_column(Text)
    document_id: Mapped[UUID | None] = mapped_column(ForeignKey("documents.id"), index=True)
    source_type: Mapped[str] = mapped_column(String(16), server_default="web")
    provider: Mapped[str] = mapped_column(String(32), server_default="legacy")
    score: Mapped[float | None]
    details: Mapped[dict] = mapped_column(JSON, server_default="{}")
    evidence: Mapped[list["Evidence"]] = relationship(viewonly=True)


class Claim(SessionChild, Base):
    __tablename__ = "claims"
    __table_args__ = (UniqueConstraint("session_id", "id"),)
    text: Mapped[str] = mapped_column(Text)
    verdict: Mapped[Verdict] = mapped_column(default=Verdict.unverified)
    evidence: Mapped[list["Evidence"]] = relationship(cascade="all, delete", passive_deletes=True)


class Evidence(Base):
    __tablename__ = "evidence"
    # Both endpoints must belong to the same session.
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "claim_id"], ["claims.session_id", "claims.id"], ondelete="CASCADE"
        ),
        ForeignKeyConstraint(
            ["session_id", "source_id"], ["sources.session_id", "sources.id"], ondelete="CASCADE"
        ),
    )
    session_id: Mapped[UUID]
    claim_id: Mapped[UUID] = mapped_column(index=True)
    source_id: Mapped[UUID] = mapped_column(index=True)
    quote: Mapped[str] = mapped_column(Text)
    locator: Mapped[str | None] = mapped_column(String(255))
    stance: Mapped[Stance]
    chunk_id: Mapped[UUID | None]
    page_number: Mapped[int | None]
    citation: Mapped[str | None] = mapped_column(String(16))


class Report(SessionChild, Base):
    __tablename__ = "reports"
    __table_args__ = (UniqueConstraint("session_id"),)
    markdown: Mapped[str] = mapped_column(Text)


class AgentEvent(SessionChild, Base):
    __tablename__ = "agent_events"
    __table_args__ = (Index("ix_events_timeline", "session_id", "created_at", "id"),)
    agent: Mapped[str] = mapped_column(String(100))
    event_type: Mapped[str] = mapped_column(String(100))
    message: Mapped[str] = mapped_column(Text)


class DocumentStatus(StrEnum):
    ready = "ready"
    needs_ocr = "needs_ocr"
    empty = "empty"


class Document(Base):
    __tablename__ = "documents"
    filename: Mapped[str] = mapped_column(String(255))
    title: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    size_bytes: Mapped[int]
    page_count: Mapped[int]
    status: Mapped[DocumentStatus]
    details: Mapped[dict] = mapped_column(JSON)
    ocr_pages: Mapped[list[int]] = mapped_column(JSON)
    # Keep untrusted files out of the web root. Neither blob loads in list queries.
    pdf: Mapped[bytes] = mapped_column(deferred=True)
    pages: Mapped[list[str]] = mapped_column(JSON, deferred=True)
