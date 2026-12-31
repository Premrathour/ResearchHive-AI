"""Local Ollama generation. No proxy, redirects, downloads or cloud fallback."""

import asyncio

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.config import Settings
from app.llm.base import Generation, ProviderError, T, Usage
from app.profiling import current


class Reply(BaseModel):
    response: str = Field(min_length=1)
    done: bool
    done_reason: str | None = None
    prompt_eval_count: int | None = Field(None, ge=0)
    eval_count: int | None = Field(None, ge=0)


class OllamaProvider:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport

    async def _generate(self, prompt: str, schema: type[BaseModel] | None = None) -> Reply:
        cfg = self.settings
        options = {
            "num_predict": cfg.llm_max_tokens,
            "temperature": 0,
            "num_ctx": cfg.llm_context_tokens,
        }
        profile = current.get()
        if profile:
            options["seed"] = profile.seed
        if cfg.ollama_cpu_only:
            options["num_gpu"] = 0
        payload = {"model": cfg.llm_model, "prompt": prompt, "options": options, "stream": False}
        if schema:
            payload["format"] = schema.model_json_schema()
        url = str(cfg.ollama_base_url).rstrip("/") + "/api/generate"
        async with httpx.AsyncClient(
            trust_env=False, transport=self.transport, timeout=cfg.llm_timeout_seconds
        ) as client:
            for attempt in range(cfg.llm_max_retries + 1):
                try:
                    async with asyncio.timeout(cfg.llm_timeout_seconds):
                        if profile:
                            profile.attempts += 1
                        response = await client.post(url, json=payload)
                    if response.status_code == 404:
                        raise ProviderError("model_not_found")
                    if response.is_success:
                        result = Reply.model_validate_json(response.content)
                        if profile and (
                            result.prompt_eval_count is not None or result.eval_count is not None
                        ):
                            profile.usage.append(
                                Usage(
                                    prompt_tokens=result.prompt_eval_count,
                                    completion_tokens=result.eval_count,
                                )
                            )
                        if not result.done or result.done_reason == "length":
                            raise ProviderError("incomplete")
                        return result
                    if response.status_code not in {408, 429, 500, 502, 503, 504}:
                        raise ProviderError("rejected")
                    failure = "rate_limit" if response.status_code == 429 else "unavailable"
                except ValidationError:
                    raise ProviderError("invalid_response") from None
                except (TimeoutError, httpx.TimeoutException):
                    failure = "timeout"
                except httpx.TransportError:
                    failure = "network"
                if attempt < cfg.llm_max_retries:
                    await asyncio.sleep(0.25 * 2**attempt)
            raise ProviderError(failure, retryable=True)

    async def generate_text(self, prompt: str) -> str:
        return (await self._generate(prompt)).response

    async def generate_json(self, prompt: str, schema: type[T]) -> Generation[T]:
        reply = await self._generate(prompt, schema)
        try:
            output = schema.model_validate_json(reply.response, strict=True)
        except ValidationError:
            raise ProviderError("invalid_response") from None
        a, b = reply.prompt_eval_count, reply.eval_count
        usage = None
        if a is not None or b is not None:
            usage = Usage(
                prompt_tokens=a,
                completion_tokens=b,
                total_tokens=a + b if a is not None and b is not None else None,
            )
        return Generation(
            provider="ollama", model=self.settings.llm_model, output=output, usage=usage
        )
