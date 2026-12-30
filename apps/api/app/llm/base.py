from typing import Generic, Literal, Protocol, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T", bound=BaseModel)


class Usage(BaseModel):
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)


class Generation(BaseModel, Generic[T]):
    provider: Literal["mock", "ollama", "openai"]
    model: str
    output: T
    usage: Usage | None = None


class ProviderError(Exception):
    def __init__(self, code: str, *, retryable: bool = False):
        self.code = code
        self.retryable = retryable
        super().__init__(f"LLM request failed ({code})")


class TextOutput(BaseModel):
    text: str


class LLMProvider(Protocol):
    async def generate_text(self, prompt: str) -> str: ...
    async def generate_json(self, prompt: str, schema: type[T]) -> Generation[T]: ...
