from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import Budget
from app.models import DocumentStatus
from app.rag.chunks import clean
from app.schemas import Question, Record

Kind = Literal["pdf", "web", "academic"]


class DocumentView(Record):
    filename: str
    title: str
    sha256: str
    size_bytes: int
    page_count: int
    status: DocumentStatus
    ocr_pages: list[int]
    details: dict[str, str]


class SourceView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    session_id: UUID
    title: str
    url: str | None
    excerpt: str | None = Field(validation_alias="content")
    source_type: Kind
    provider: str
    score: float | None
    details: dict
    retrieved_at: datetime = Field(validation_alias="created_at")

    @field_validator("retrieved_at")
    @classmethod
    def in_utc(cls, value: datetime) -> datetime:
        return Record.in_utc(value)


class QueryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: Question

    @field_validator("query")
    @classmethod
    def normalized(cls, value: str) -> str:
        if not (query := clean(value)):
            raise ValueError("Enter a search query")
        return query


class SearchInput(QueryInput):
    session_id: UUID
    limit: int | None = Field(None, ge=1, le=20)


class SearchOutput(BaseModel):
    sources: list[SourceView]
    providers: dict[str, str]


class RetrievalInput(QueryInput):
    document_ids: list[UUID] | None = Field(None, max_length=100)
    source_types: list[Kind] = Field(
        default_factory=lambda: ["pdf", "web", "academic"], min_length=1, max_length=3
    )
    top_k: int | None = Field(None, ge=1, le=50)
    min_similarity: float | None = Field(None, ge=-1, le=1)


class SemanticInput(RetrievalInput):
    session_id: UUID | None = None


class Passage(BaseModel):
    source_id: UUID
    session_id: UUID | None
    document_id: UUID | None
    source_type: Kind
    title: str
    url: str | None
    provider: str
    retrieved_at: datetime
    details: dict
    page_number: int | None
    chunk_index: int
    chunk_id: UUID
    text: str
    similarity: float


class RetrievalOutput(BaseModel):
    evidence: list[Passage]
    insufficient_evidence: bool
    embedding_provider: str
    providers: dict[str, str] = Field(default_factory=dict)


class RetrievalConfig(BaseModel):
    embedding_provider: Literal["mock", "bge"]
    max_pdf_mb: int
    embedding_model: str | None
    offline_mode: bool
    web_provider: str
    academic_provider: str
    quick_budget: Budget
    deep_budget: Budget
    ollama_status: Literal["available", "missing_model", "unreachable"] | None


class OfflineQuestion(QueryInput):
    document_ids: list[UUID] = Field(min_length=1, max_length=100)


class OfflineAnswer(RetrievalOutput):
    answer: str | None
    llm_model: str
