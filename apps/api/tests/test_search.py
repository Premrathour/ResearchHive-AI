import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.config import Settings
from app.rag.providers import SearchProviders
from app.rag.search import Hit, arxiv, deduplicate, openalex, public_url, tavily

ROOT = "/api/v1"
SESSION = ROOT + "/research/sessions"
URL = "https://example.org/paper"
WEB = {
    "results": [
        {
            "title": "  Sample  page  ",
            "url": URL + "/?utm_source=a#anchor",
            "content": "Solar  \n cells",
            "score": 0.86,
        },
        {"title": "copy", "url": URL},
        {"url": "javascript:alert(1)"},
    ]
}
ACADEMIC = {
    "results": [
        {
            "title": "Test record",
            "doi": "https://doi.org/10.1234/Test",
            "authorships": [{"author": {"display_name": "Fixture author"}}],
            "publication_year": 2023,
            "primary_topic": {"display_name": "Energy"},
            "abstract_inverted_index": {"storage": [1], "Solar": [0]},
            "cited_by_count": 0,
        },
        {"title": "Only a title", "authorships": None, "primary_location": None},
    ]
}
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:a="http://arxiv.org/schemas/atom">
<entry><title>Another title</title><id>https://arxiv.org/abs/example</id>
<summary>Solar production</summary><published>2022-01-01</published>
<author><name>Example</name></author><a:doi>10.1234/test</a:doi>
<a:primary_category term="cs.AI"/></entry></feed>"""


def test_web_normalization():
    hits = deduplicate(tavily(WEB))
    assert len(hits) == 1
    hit = hits[0]
    assert (hit.title, hit.excerpt, hit.url, hit.score) == ("Sample page", "Solar cells", URL, 0.86)
    assert public_url("https://Example.org:443/x?b=1&a=2") == "https://example.org/x?a=2&b=1"


@pytest.mark.parametrize(
    "bad",
    [
        "file:///x",
        "http://127.0.0.1",
        "http://[::1]",
        "http://localhost",
        "http://169.254.169.254",
        "https://u:p@example.com",
        "data:text/json,1",
    ],
)
def test_unsafe_url(bad):
    assert public_url(bad) is None


def test_academic_normalization():
    work, partial = openalex(ACADEMIC)
    paper = work.paper
    assert (paper.authors, paper.year, paper.category) == (["Fixture author"], 2023, "Energy")
    assert work.excerpt == "Solar storage" and paper.citations == 0
    assert work.url == "https://doi.org/10.1234/test"
    assert partial.paper.authors == [] and partial.paper.doi is None
    entry = arxiv(ATOM)[0]
    assert entry.paper.year == 2022 and entry.paper.category == "cs.AI"
    assert entry.paper.authors == ["Example"]
    assert entry.paper.citations is None
    assert deduplicate([work, entry]) == [work]


@pytest.mark.parametrize(
    ("status", "error", "attempts"),
    [
        (401, "authentication", 1),
        (500, "unavailable", 2),
        (200, "invalid_response", 1),
        (0, "timeout", 2),
        (429, "rate_limited", 1),
    ],
)
def test_failure_budget(status, error, attempts):
    calls = []

    def respond(request):
        calls.append(request)
        if not status:
            raise httpx.ReadTimeout("simulated")
        return httpx.Response(status, content=b"not JSON", headers={"Retry-After": "300"})

    settings = Settings(
        _env_file=None, web_provider="tavily", tavily_api_key=uuid4().hex, search_max_retries=1
    )
    service = SearchProviders(settings, httpx.MockTransport(respond))
    hits, results = asyncio.run(service.gather("search", ["web"], 5))
    assert hits == [] and results == {"tavily": error}
    assert len(calls) == attempts


def test_no_credentials_and_mock(settings):
    service = SearchProviders(settings)
    assert asyncio.run(service.gather("query", ["web"], 2)) == ([], {"mock": "mock"})
    fixture = Hit(title="Fixture", source_type="web", provider="fixture", url=URL)
    service.mock.fixtures = (fixture,)
    assert asyncio.run(service.search("mock", "query", 1))[0].provider == "mock"
    settings.academic_provider = "openalex"
    assert asyncio.run(service.gather("query", ["academic"], 2)) == (
        [],
        {"openalex": "missing_or_invalid_key"},
    )


def test_web_and_academic_integration(client: TestClient, settings: Settings):
    settings.web_provider = "tavily"
    settings.academic_provider = "both"
    settings.tavily_api_key = SecretStr(uuid4().hex)
    settings.openalex_api_key = SecretStr(uuid4().hex)
    calls = []

    def handle(request: httpx.Request):
        calls.append(request.url.host)
        if request.url.host == "api.tavily.com":
            body = json.loads(request.content)
            assert body["query"] == "Solar cells"
            assert request.headers["authorization"].startswith("Bearer ")
            return httpx.Response(200, json=WEB)
        if request.url.host == "api.openalex.org":
            assert request.url.params["api_key"] == settings.openalex_api_key.get_secret_value()
            return httpx.Response(200, json=ACADEMIC)
        assert request.url.host == "export.arxiv.org"
        assert request.url.params["search_query"] == 'all:"Solar" AND all:"cells"'
        return httpx.Response(200, content=ATOM)

    client.app.state.providers.transport = httpx.MockTransport(handle)
    a, b = [client.post(SESSION, json={"question": q}).json()["id"] for q in ["A", "B"]]
    params = {"session_id": a, "query": " Solar    cells "}
    output = client.post(ROOT + "/search/web", json=params)
    assert output.status_code == 200, output.text
    row = output.json()["sources"][0]
    assert row["retrieved_at"].endswith("Z")
    assert row["excerpt"] == "Solar cells"
    assert client.post(ROOT + "/search/web", json=params).json()["sources"] == [row]
    papers = client.post(ROOT + "/search/academic", json=params).json()
    assert len(papers["sources"]) == 2
    assert papers["providers"] == {"arxiv": "ok", "openalex": "ok"}
    assert calls.count("export.arxiv.org") == 1
    query = {"session_id": a, "query": "Solar", "source_types": ["academic"]}
    result = client.post(ROOT + "/retrieval/search", json=query).json()
    assert [item["source_type"] for item in result["evidence"]] == ["academic"]
    assert client.post(ROOT + "/retrieval/search", json={**query, "session_id": b}).json()[
        "insufficient_evidence"
    ]
    path = f"{SESSION}/{a}/evidence"
    result = client.post(path, json={"query": "Solar cells", "source_types": ["web"]}).json()
    assert result["evidence"][0]["source_id"] == row["id"]
    assert result["evidence"][0]["url"] == URL
    assert client.delete(f"{SESSION}/{b}/sources/{row['id']}").status_code == 404
    assert client.delete(f"{SESSION}/{a}/sources/{row['id']}").status_code == 204
    index = client.app.state.index
    assert index._client.count(index.name).count == 1
    assert client.delete(f"{SESSION}/{a}").status_code == 204
    assert index._client.count(index.name).count == 0


def test_blended_results_and_partial_failure(settings):
    settings.web_provider = "tavily"
    settings.academic_provider = "openalex"
    settings.tavily_api_key = SecretStr(uuid4().hex)
    settings.openalex_api_key = SecretStr(uuid4().hex)

    def handle(request):
        if request.url.host == "api.tavily.com":
            return httpx.Response(200, json={"results": [{"url": URL}, {"url": URL + "2"}]})
        return httpx.Response(200, json=ACADEMIC)

    providers = SearchProviders(settings, httpx.MockTransport(handle))
    hits, _ = asyncio.run(providers.gather("energy", ["web", "academic"], 2))
    assert [hit.provider for hit in hits] == ["tavily", "openalex"]
    settings.tavily_api_key = None
    hits, statuses = asyncio.run(providers.gather("energy", ["web", "academic"], 2))
    assert statuses["tavily"] == "missing_or_invalid_key"
    assert hits[0].provider == "openalex"


def test_arxiv_refuses_entities(settings):
    settings.academic_provider = "arxiv"
    xml = b'<!DOCTYPE feed [<!ENTITY entry "text">]><feed>&entry;</feed>'
    service = SearchProviders(
        settings, httpx.MockTransport(lambda r: httpx.Response(200, content=xml))
    )
    result = asyncio.run(service.gather("solar", ["academic"], 3))
    assert result == ([], {"arxiv": "invalid_response"})
