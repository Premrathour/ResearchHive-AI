import asyncio
import math
import time
from collections import OrderedDict

from ddgs import DDGS
from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException

from app.config import Settings
from app.rag.search import Hit, deduplicate, public_url, string


class SearchFailure(Exception):
    """Only public failure codes cross the API boundary."""


class DDGSSearch:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.cache: OrderedDict[tuple[str, int], tuple[float, list[Hit]]] = OrderedDict()
        self.lock = asyncio.Lock()
        self.next_allowed = 0.0

    def _fetch(self, query: str, limit: int) -> list[Hit]:
        client = DDGS(timeout=math.ceil(self.settings.search_timeout_seconds), verify=True)
        rows = client.text(query, backend="duckduckgo", max_results=limit)
        hits = []
        for row in rows:
            if isinstance(row, dict) and (url := public_url(row.get("href"))):
                hits.append(
                    Hit(
                        provider="ddgs",
                        source_type="web",
                        url=url,
                        title=string(row.get("title")) or url,
                        excerpt=string(row.get("body"))[:12000],
                    )
                )
        return deduplicate(hits)[:limit]

    async def search(self, query: str, limit: int) -> list[Hit]:
        key = (query, limit)
        timeout = self.settings.search_timeout_seconds
        async with self.lock:
            cached = self.cache.get(key)
            if cached and cached[0] > time.monotonic():
                return cached[1]
            for attempt in range(self.settings.search_max_retries + 1):
                wait = self.next_allowed - time.monotonic()
                if wait > timeout:
                    raise SearchFailure("rate_limited")
                await asyncio.sleep(max(0, wait))
                try:
                    async with asyncio.timeout(timeout):
                        hits = await asyncio.to_thread(self._fetch, query, limit)
                    self.cache[key] = (time.monotonic() + 300, hits)
                    if len(self.cache) > 128:
                        self.cache.popitem(last=False)
                    return hits
                except (TimeoutError, TimeoutException):
                    failure = "timeout"
                except DDGSException as exc:
                    reason = str(exc).lower()
                    if isinstance(exc, RatelimitException) or any(
                        term in reason
                        for term in ("429", "ratelimit", "rate limit", "403", "captcha")
                    ):
                        self.next_allowed = time.monotonic() + 120
                        raise SearchFailure("rate_limited") from None
                    if "no results" in reason:
                        raise SearchFailure("no_results") from None
                    failure = "unavailable"
                except Exception:
                    raise SearchFailure("unavailable") from None
                finally:
                    self.next_allowed = max(self.next_allowed, time.monotonic() + 2)
                if attempt < self.settings.search_max_retries:
                    await asyncio.sleep(0.25 * 2**attempt)
            raise SearchFailure(failure)
