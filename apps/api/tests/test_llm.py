import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError

from app.config import Settings
from app.llm import OpenAIProvider, get_provider
from app.llm.base import ProviderError
from app.llm.smoke import Greeting


@pytest.mark.parametrize(
    "params",
    [
        {"llm_provider": "unknown"},
        {"llm_provider": "openai"},
        {"llm_max_retries": 5},
        {"llm_timeout_seconds": 0},
        {"llm_base_url": "http://example.com"},
        {"cors_origins": ["*"]},
        {"database_url": "mysql://example.com"},
    ],
)
def test_invalid_configuration(params: dict):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **params)


def test_deterministic_mock():
    provider = get_provider(Settings(_env_file=None, llm_provider="mock"))
    first = asyncio.run(provider.generate_json("hi", Greeting))
    assert first == asyncio.run(provider.generate_json("hi", Greeting))
    assert first.provider == "mock"
    assert first.output.message == "mock"
    assert first.usage is None


@pytest.fixture
def config() -> Settings:
    return Settings(
        _env_file=None,
        llm_provider="openai",
        llm_api_key=uuid4().hex,
        llm_base_url="https://provider.invalid/v1",
        llm_max_retries=1,
    )


def test_retry_and_usage(config: Settings):
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        assert request.url.path == "/v1/chat/completions"
        assert json.loads(request.content)["response_format"]["type"] == "json_object"
        assert request.headers["authorization"] == "Bearer " + config.llm_api_key.get_secret_value()
        if attempts == 1:
            return httpx.Response(429)
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"message":"hi"}'}}],
                "usage": {"total_tokens": 12},
            },
        )

    provider = OpenAIProvider(config, httpx.MockTransport(handler))
    result = asyncio.run(provider.generate_json("hello", Greeting))
    assert attempts == 2
    assert result.provider == "openai"
    assert result.output.message == "hi"
    assert result.usage.total_tokens == 12


@pytest.mark.parametrize(
    ("status", "code", "count"),
    [
        (401, "authentication", 1),
        (200, "invalid_response", 1),
        (500, "unavailable", 2),
        (0, "timeout", 2),
    ],
)
def test_errors_never_fall_back(config: Settings, status: int, code: str, count: int):
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if not status:
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(status, json={"choices": [{"message": {"content": "{}"}}]})

    provider = OpenAIProvider(config, httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as error:
        asyncio.run(provider.generate_json("hello", Greeting))
    assert error.value.code == code
    assert attempts == count
