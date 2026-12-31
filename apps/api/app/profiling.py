"""Opt-in, task-local measurements. Never record prompts, queries or passage text."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import perf_counter
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.llm.base import Usage


@dataclass
class Profile:
    stages_ms: dict[str, float] = field(default_factory=dict)
    seed: int = 42
    calls: int = 0
    attempts: int = 0
    usage: list["Usage"] = field(default_factory=list)

    def result(self) -> dict:
        def total(key: str) -> int | None:
            values = [getattr(u, key) for u in self.usage]
            return sum(values) if values and None not in values else None

        return {
            "stages_ms": {k: round(v, 3) for k, v in self.stages_ms.items()},
            "llm_calls": self.calls,
            "http_attempts": self.attempts,
            "usage_records": len(self.usage),
            "prompt_tokens": total("prompt_tokens"),
            "output_tokens": total("completion_tokens"),
        }


current: ContextVar[Profile | None] = ContextVar("profile", default=None)


@contextmanager
def capture() -> Iterator[Profile]:
    profile = Profile()
    token = current.set(profile)
    try:
        yield profile
    finally:
        current.reset(token)


@contextmanager
def timed(stage: str) -> Iterator[None]:
    profile = current.get()
    if profile is None:
        yield
        return
    start = perf_counter()
    try:
        yield
    finally:
        profile.stages_ms[stage] = profile.stages_ms.get(stage, 0) + (perf_counter() - start) * 1000
