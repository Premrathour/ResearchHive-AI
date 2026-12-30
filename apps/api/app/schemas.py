from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator, model_validator
from pydantic.json_schema import SkipJsonSchema

from app.models import Mode, Status

Question = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2000, pattern=r"^[^\x00]+$"),
]


class CreateSession(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: Question
    mode: Mode = Mode.quick


class UpdateSession(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"minProperties": 1})
    question: Question | SkipJsonSchema[None] = None
    mode: Mode | SkipJsonSchema[None] = None

    @model_validator(mode="after")
    def require_changes(self) -> "UpdateSession":
        if not self.model_fields_set or None in self.model_dump(exclude_unset=True).values():
            raise ValueError("Provide a non-null question or mode")
        return self


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def in_utc(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=UTC)


class SessionView(Record):
    question: str
    mode: Mode
    status: Status


class EventView(Record):
    session_id: UUID
    agent: str
    event_type: str
    message: str


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    database: Literal["connected"] = "connected"


class PublicConfig(BaseModel):
    provider: Literal["mock", "ollama", "openai"]
    model: str
    modes: list[Mode]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
