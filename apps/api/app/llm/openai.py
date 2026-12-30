import asyncio
import json

import httpx

from app.config import Settings
from app.llm.base import Generation, ProviderError, T, TextOutput, Usage


class OpenAIProvider:
    """OpenAI-compatible Chat Completions with JSON mode and local schema validation."""

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        if settings.llm_provider != "openai" or not settings.llm_api_key:
            raise ProviderError("configuration")
        self.settings = settings
        self.transport = transport

    async def generate_text(self, prompt: str) -> str:
        return (await self.generate_json(prompt, TextOutput)).output.text

    async def generate_json(self, prompt: str, schema: type[T]) -> Generation[T]:
        settings = self.settings
        payload = {
            "model": settings.llm_model,
            "max_tokens": settings.llm_max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": "Return only JSON matching this schema: "
                    + json.dumps(schema.model_json_schema()),
                },
                {"role": "user", "content": prompt},
            ],
        }
        async with httpx.AsyncClient(
            transport=self.transport, timeout=settings.llm_timeout_seconds
        ) as client:
            attempt = 0
            while True:
                try:
                    response = await self._post(client, payload)
                    return self._parse(response, schema)
                except ProviderError as exc:
                    if not exc.retryable or attempt == settings.llm_max_retries:
                        raise
                    await asyncio.sleep(0.25 * 2**attempt)
                    attempt += 1

    async def _post(self, client: httpx.AsyncClient, payload: dict) -> httpx.Response:
        key = self.settings.llm_api_key
        if not key:
            raise ProviderError("configuration")
        try:
            async with asyncio.timeout(self.settings.llm_timeout_seconds):
                response = await client.post(
                    str(self.settings.llm_base_url).rstrip("/") + "/chat/completions",
                    headers={"Authorization": f"Bearer {key.get_secret_value().strip()}"},
                    json=payload,
                )
        except (TimeoutError, httpx.TimeoutException):
            raise ProviderError("timeout", retryable=True) from None
        except httpx.TransportError:
            raise ProviderError("network", retryable=True) from None
        if response.status_code in {401, 403}:
            raise ProviderError("authentication")
        if response.status_code == 429:
            raise ProviderError("rate_limit", retryable=True)
        if response.status_code == 408 or response.is_server_error:
            raise ProviderError("unavailable", retryable=True)
        if not response.is_success:
            raise ProviderError("rejected")
        return response

    def _parse(self, response: httpx.Response, schema: type[T]) -> Generation[T]:
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            usage = Usage.model_validate(data["usage"]) if data.get("usage") else None
            return Generation(
                provider="openai",
                model=data.get("model") or self.settings.llm_model,
                output=schema.model_validate_json(content),
                usage=usage,
            )
        except (KeyError, IndexError, ValueError, TypeError):
            raise ProviderError("invalid_response") from None
