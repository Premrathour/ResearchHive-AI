from pydantic import ValidationError

from app.llm.base import Generation, ProviderError, T


class MockProvider:
    """A fixed, schema-checked fixture. No generated claims or usage estimates."""

    def __init__(self, fixture: dict[str, object] | None = None):
        self.fixture = fixture if fixture is not None else {"message": "mock"}

    async def generate_text(self, prompt: str) -> str:
        return "mock"

    async def generate_json(self, prompt: str, schema: type[T]) -> Generation[T]:
        try:
            output = schema.model_validate(self.fixture)
        except ValidationError:
            raise ProviderError("invalid_mock_fixture") from None
        return Generation(provider="mock", model="deterministic", output=output)
