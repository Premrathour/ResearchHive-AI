import asyncio
import json
import re
import time
from collections import defaultdict
from itertools import zip_longest
from xml.etree.ElementTree import ParseError

import httpx
from defusedxml.common import DefusedXmlException
from pydantic import SecretStr

from app.config import Settings
from app.rag.chunks import clean
from app.rag.ddgs_search import DDGSSearch, SearchFailure
from app.rag.search import Hit, arxiv, crossref, deduplicate, openalex, tavily


class MockSearch:
    """Offline by default. Explicit fixtures are for tests and never presented as live."""

    def __init__(self, fixtures: tuple[Hit, ...] = ()):
        self.fixtures = fixtures

    async def search(self, query: str, limit: int) -> list[Hit]:
        return [hit.model_copy(update={"provider": "mock"}) for hit in self.fixtures[:limit]]


def key(secret: SecretStr | None) -> str:
    value = secret.get_secret_value().strip() if secret else ""
    if not value or not value.isascii() or not value.isprintable():
        raise SearchFailure("missing_or_invalid_key")
    return value


class SearchProviders:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.settings = settings
        self.transport = transport
        self.locks = defaultdict(asyncio.Lock)
        self.next_allowed: dict[str, float] = {}
        self.mock = MockSearch()
        self.ddgs = DDGSSearch(settings)

    async def _request(self, provider: str, method: str, url: str, **kwargs) -> bytes:
        delay = {"crossref": 1.1, "arxiv": 3.1, "openalex": 0.12, "tavily": 0.25}[provider]
        timeout = self.settings.search_timeout_seconds
        async with httpx.AsyncClient(
            transport=self.transport, timeout=timeout, follow_redirects=False
        ) as client:
            for attempt in range(self.settings.search_max_retries + 1):
                async with self.locks[provider]:
                    wait = self.next_allowed.get(provider, 0) - time.monotonic()
                    if wait > timeout:
                        raise SearchFailure("rate_limited")
                    if wait > 0:
                        await asyncio.sleep(wait)
                    try:
                        async with (
                            asyncio.timeout(timeout),
                            client.stream(method, url, **kwargs) as r,
                        ):
                            if r.status_code == 200:
                                body = bytearray()
                                async for block in r.aiter_bytes(65536):
                                    body.extend(block)
                                    if len(body) > 5_000_000:
                                        raise SearchFailure("response_too_large")
                                return bytes(body)
                            if r.status_code in {401, 403}:
                                raise SearchFailure("authentication")
                            if r.status_code == 429:
                                delay = max(delay, retry_after(r.headers.get("retry-after")))
                                failure = "rate_limited"
                            elif r.status_code == 408 or r.is_server_error:
                                failure = "unavailable"
                            else:
                                raise SearchFailure("rejected")
                    except (TimeoutError, httpx.TimeoutException):
                        failure = "timeout"
                    except httpx.HTTPError:
                        failure = "network"
                    finally:
                        self.next_allowed[provider] = time.monotonic() + delay
                if attempt < self.settings.search_max_retries:
                    await asyncio.sleep(0.25 * 2**attempt)
            raise SearchFailure(failure)

    async def search(self, name: str, query: str, limit: int) -> list[Hit]:
        query = clean(query)
        settings = self.settings
        if settings.offline_mode:
            raise SearchFailure("offline")
        if name == "ddgs":
            return await self.ddgs.search(query, limit)
        if name == "mock":
            return await self.mock.search(query, limit)
        try:
            if name == "tavily":
                body = await self._request(
                    name,
                    "POST",
                    "https://api.tavily.com/search",
                    headers={"Authorization": "Bearer " + key(settings.tavily_api_key)},
                    json={
                        "query": query[:400],
                        "max_results": limit,
                        "search_depth": settings.tavily_depth,
                        "include_answer": False,
                        "include_raw_content": False,
                    },
                )
                hits = tavily(json.loads(body))
            elif name == "crossref":
                body = await self._request(
                    name,
                    "GET",
                    "https://api.crossref.org/works",
                    params={"query.bibliographic": query, "rows": limit},
                    headers={"User-Agent": "ResearchHiveAI/0.2"},
                )
                hits = crossref(json.loads(body))
            elif name == "openalex":
                body = await self._request(
                    name,
                    "GET",
                    "https://api.openalex.org/works",
                    params={
                        "search": query,
                        "per_page": limit,
                        "api_key": key(settings.openalex_api_key),
                    },
                )
                hits = openalex(json.loads(body))
            elif name == "arxiv":
                terms = re.findall(r"[\w-]+", query)[:24]
                if not terms:
                    return []
                body = await self._request(
                    name,
                    "GET",
                    "https://export.arxiv.org/api/query",
                    headers={
                        "User-Agent": ("ResearchHiveAI/0.2 " + settings.arxiv_contact).strip()
                    },
                    params={
                        "search_query": " AND ".join(f'all:"{term}"' for term in terms),
                        "max_results": limit,
                        "sortBy": "relevance",
                    },
                )
                hits = arxiv(body)
            else:
                raise SearchFailure("unknown_provider")
            return deduplicate(hits)[:limit]
        except (
            ParseError,
            DefusedXmlException,
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
            OverflowError,
            RecursionError,
        ):
            raise SearchFailure("invalid_response") from None

    async def gather(
        self, query: str, kinds: list[str], limit: int
    ) -> tuple[list[Hit], dict[str, str]]:
        names = []
        if "web" in kinds:
            names.append(self.settings.web_provider)
        if "academic" in kinds:
            mode = self.settings.academic_provider
            names.extend(
                {"free": ["arxiv", "crossref"], "both": ["openalex", "arxiv"]}.get(mode, [mode])
            )
        names = list(dict.fromkeys(names))

        async def run(name: str) -> tuple[list[Hit], str]:
            try:
                async with asyncio.timeout(
                    (self.settings.search_max_retries + 1)
                    * (self.settings.search_timeout_seconds + 4)
                ):
                    results = await self.search(name, query, limit)
                return results, "mock" if name == "mock" else "ok"
            except SearchFailure as exc:
                return [], str(exc)
            except TimeoutError:
                return [], "timeout"

        results = await asyncio.gather(*(run(name) for name in names))
        statuses = {name: status for name, (_, status) in zip(names, results, strict=True)}
        # Interleave provider ranks. A full web response must not crowd out academic papers.
        ranked = zip_longest(*(group for group, _ in results))
        hits = deduplicate(
            hit for rank in ranked for hit in rank if hit and hit.source_type in kinds
        )
        return hits[:limit], statuses


def retry_after(header: str | None) -> float:
    from email.utils import parsedate_to_datetime

    if not header:
        return 3
    try:
        if header.isdigit():
            return float(header)
        return max(0, parsedate_to_datetime(header).timestamp() - time.time())
    except (TypeError, ValueError, OverflowError):
        return 3
