import asyncio
import json

import httpx
import pytest
from ddgs.exceptions import RatelimitException
from pydantic import ValidationError

from app.config import Settings
from app.llm import OllamaProvider, get_provider
from app.llm.base import ProviderError
from app.llm.smoke import Greeting
from app.rag.providers import SearchProviders


def test_defaults_and_local_guard():
    cfg = Settings(_env_file=None)
    assert isinstance(get_provider(cfg), OllamaProvider)
    assert cfg.llm_model == "qwen2.5:3b" and cfg.embedding_device == "cpu"
    assert (cfg.web_provider, cfg.academic_provider) == ("ddgs", "free")
    for override in [
        {"ollama_base_url": "https://example.com"},
        {"llm_model": "some:cloud"},
        {"offline_mode": True, "llm_provider": "openai"},
    ]:
        with pytest.raises(ValidationError):
            Settings(_env_file=None, **override)


def test_ollama_outputs():
    def handle(request):
        assert str(request.url) == "http://localhost:11434/api/generate"
        data = json.loads(request.content)
        assert "authorization" not in request.headers
        assert data["model"] == "qwen2.5:7b" and data["options"]["num_gpu"] == 0
        text = "hello"
        if "format" in data:
            assert data["format"] == Greeting.model_json_schema()
            text = json.dumps({"message": "hello"})
        return httpx.Response(
            200, json={"response": text, "done": True, "prompt_eval_count": 3, "eval_count": 2}
        )

    cfg = Settings(_env_file=None, llm_model="qwen2.5:7b", ollama_cpu_only=True)
    provider = OllamaProvider(cfg, httpx.MockTransport(handle))
    assert asyncio.run(provider.generate_text("hi")) == "hello"
    result = asyncio.run(provider.generate_json("hi", Greeting))
    assert result.output.message == "hello" and result.usage.total_tokens == 5


@pytest.mark.parametrize(
    ("status", "code", "count"),
    [
        (0, "timeout", 2),
        (404, "model_not_found", 1),
        (200, "invalid_response", 1),
        (503, "unavailable", 2),
    ],
)
def test_ollama_failure(status, code, count):
    calls = []

    def handle(request):
        calls.append(request)
        if not status:
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(status, json={"done": True, "response": "{}"})

    cfg = Settings(_env_file=None, llm_max_retries=1)
    with pytest.raises(ProviderError) as exc:
        asyncio.run(OllamaProvider(cfg, httpx.MockTransport(handle)).generate_json("hi", Greeting))
    assert exc.value.code == code and len(calls) == count


def test_ddgs_cache(monkeypatch):
    calls = []

    def text(self, query, **opts):
        calls.append((query, opts))
        return [
            {"title": "Test", "href": "https://example.org/a#x", "body": "passage"},
            {"href": "https://example.org/a"},
            {"href": "http://localhost"},
        ]

    monkeypatch.setattr("ddgs.ddgs.DDGS.text", text)
    search = SearchProviders(Settings(_env_file=None))
    for _ in range(2):
        hits, status = asyncio.run(search.gather("  sample query ", ["web"], 2))
        assert status == {"ddgs": "ok"} and len(hits) == 1 and hits[0].excerpt == "passage"
    assert calls == [("sample query", {"backend": "duckduckgo", "max_results": 2})]


def test_ddgs_backoff(monkeypatch):
    calls = []

    def blocked(*args):
        calls.append(1)
        raise RatelimitException()

    search = SearchProviders(Settings(_env_file=None))
    monkeypatch.setattr(search.ddgs, "_fetch", blocked)
    for _ in range(2):
        assert asyncio.run(search.gather("term", ["web"], 2)) == ([], {"ddgs": "rate_limited"})
    assert len(calls) == 1


def test_crossref_partial():
    def handle(request):
        if request.url.host == "export.arxiv.org":
            return httpx.Response(403)
        assert request.url.host == "api.crossref.org"
        return httpx.Response(
            200,
            json={
                "message": {
                    "items": [
                        {
                            "DOI": "10.1234/test",
                            "title": ["Title"],
                            "author": [{"family": "Test"}],
                            "published": {"date-parts": [[2024]]},
                            "abstract": "<p>Example</p>",
                            "is-referenced-by-count": 2,
                        }
                    ]
                }
            },
        )

    search = SearchProviders(Settings(_env_file=None), httpx.MockTransport(handle))
    hits, status = asyncio.run(search.gather("term", ["academic"], 2))
    assert status == {"arxiv": "authentication", "crossref": "ok"}
    assert hits[0].paper.year == 2024 and hits[0].paper.authors == ["Test"]
    assert hits[0].excerpt == "Example" and hits[0].paper.citations == 2


def test_offline_search():
    service = SearchProviders(Settings(_env_file=None, offline_mode=True))
    hits, status = asyncio.run(service.gather("private", ["web", "academic"], 3))
    assert hits == [] and status == dict.fromkeys(["arxiv", "crossref", "ddgs"], "offline")


@pytest.mark.parametrize(
    "model,status", [("qwen2.5:3b", "available"), ("other", "missing_model"), (None, "unreachable")]
)
def test_dashboard_local_configuration(client, settings, monkeypatch, model, status):
    settings.llm_provider = "ollama"
    settings.offline_mode = True

    async def tags(self, url):
        assert url == "http://localhost:11434/api/tags"
        if not model:
            raise httpx.ConnectError("private detail")
        return httpx.Response(
            200, request=httpx.Request("GET", url), json={"models": [{"name": model}]}
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", tags)
    assert client.get("/api/v1/retrieval/config").json()["ollama_status"] is None
    result = client.get("/api/v1/retrieval/config?check_ollama=true")
    data = result.json()
    assert data["ollama_status"] == status and data["offline_mode"]
    assert data["deep_budget"]["sources"] == 15
    for sensitive in ("key", "base_url", "private detail", "qdrant_path", "database_url"):
        assert sensitive not in result.text
