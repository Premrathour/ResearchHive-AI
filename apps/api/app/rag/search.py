"""Normalize provider records without fetching returned URLs or interpreting their contents."""

import ipaddress
import math
import re
from collections.abc import Iterable
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from defusedxml import ElementTree
from pydantic import BaseModel, Field

from app.rag.chunks import clean


class Paper(BaseModel):
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    doi: str | None = None
    citations: int | None = None
    category: str | None = None


class Hit(BaseModel):
    title: str
    url: str | None = None
    excerpt: str = ""
    source_type: Literal["web", "academic"]
    provider: str
    score: float | None = None
    paper: Paper | None = None

    def identities(self) -> list[str]:
        keys = []
        if self.paper and self.paper.doi:
            keys.append("doi:" + self.paper.doi)
        if self.url:
            keys.append("url:" + self.url)
        if self.source_type == "academic" and self.title:
            keys.append("title:" + clean(self.title).casefold())
        return keys


def deduplicate(hits: Iterable[Hit]) -> list[Hit]:
    result = []
    seen: set[str] = set()
    for hit in hits:
        keys = hit.identities()
        if keys and seen.isdisjoint(keys):
            result.append(hit)
        seen.update(keys)
    return result


def public_url(raw: object) -> str | None:
    if not isinstance(raw, str) or len(raw) > 4096 or "\\" in raw or not raw.isprintable():
        return None
    try:
        url = urlsplit(raw.strip())
        host = (url.hostname or "").lower().rstrip(".")
        if (
            url.scheme not in {"http", "https"}
            or not host
            or url.username is not None
            or host.endswith((".local", ".localhost", ".internal"))
        ):
            return None
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            if "." not in host or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host):
                return None
        else:
            if not address.is_global or address.is_multicast:
                return None
            if address.version == 6:
                host = f"[{host}]"
        if url.port and url.port != {"http": 80, "https": 443}[url.scheme]:
            host += f":{url.port}"
        params = sorted(
            (k, v)
            for k, v in parse_qsl(url.query, keep_blank_values=True)
            if not k.lower().startswith("utm_")
            and k.lower() not in {"gclid", "fbclid", "api_key", "token", "access_token"}
        )
        return urlunsplit((url.scheme, host, url.path.rstrip("/"), urlencode(params), ""))
    except ValueError:
        return None


def string(value: object) -> str:
    return clean(value) if isinstance(value, str) else ""


def doi(value: object) -> str | None:
    result = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", string(value).lower())
    return result if re.fullmatch(r"10\.\d{4,9}/\S+", result) else None


def number(value: object) -> float | None:
    return value if isinstance(value, (int, float)) and math.isfinite(value) else None


def tavily(data: dict) -> list[Hit]:
    hits = []
    for row in data["results"]:
        if not isinstance(row, dict) or not (url := public_url(row.get("url"))):
            continue
        hits.append(
            Hit(
                title=string(row.get("title")) or url,
                url=url,
                provider="tavily",
                source_type="web",
                excerpt=string(row.get("content"))[:12000],
                score=number(row.get("score")),
            )
        )
    return hits


def abstract(index: object) -> str:
    if not isinstance(index, dict):
        return ""
    tokens = [
        (position, word)
        for word, positions in index.items()
        if isinstance(positions, list)
        for position in positions
        if isinstance(position, int) and position >= 0
    ]
    return clean(" ".join(word for _, word in sorted(tokens)))[:16000]


def openalex(data: dict) -> list[Hit]:
    hits = []
    for row in data["results"]:
        if not isinstance(row, dict):
            continue
        title = string(row.get("title") or row.get("display_name"))
        identifier = doi(row.get("doi"))
        url = (
            public_url((row.get("primary_location") or {}).get("landing_page_url"))
            or (public_url("https://doi.org/" + identifier) if identifier else None)
            or public_url(row.get("id"))
        )
        if not title and not url:
            continue
        authors = [
            name
            for item in (row.get("authorships") or [])
            if isinstance(item, dict)
            if (name := string((item.get("author") or {}).get("display_name")))
        ]
        paper = Paper(
            authors=authors,
            year=row.get("publication_year"),
            doi=identifier,
            citations=row.get("cited_by_count"),
            category=string((row.get("primary_topic") or {}).get("display_name")) or None,
        )
        hits.append(
            Hit(
                title=title or url,
                url=url,
                source_type="academic",
                provider="openalex",
                excerpt=abstract(row.get("abstract_inverted_index")),
                paper=paper,
                score=number(row.get("relevance_score")),
            )
        )
    return hits


def arxiv(xml: bytes) -> list[Hit]:
    feed = ElementTree.fromstring(xml, forbid_dtd=True)
    if feed.tag != "{http://www.w3.org/2005/Atom}feed":
        raise ValueError("Unexpected response")
    hits = []
    for entry in feed.findall("{*}entry"):
        if (
            entry.findtext("{*}id", "").endswith("/api/errors")
            or entry.findtext("{*}title") == "Error"
        ):
            raise ValueError("arXiv rejected query")
        title = string(entry.findtext("{*}title"))
        url = public_url(entry.findtext("{*}id"))
        if not title and not url:
            continue
        year = entry.findtext("{*}published", "")[:4]
        category = entry.find("{*}primary_category")
        if category is None:
            category = entry.find("{*}category")
        paper = Paper(
            authors=[string(n.text) for n in entry.findall("{*}author/{*}name") if n.text],
            year=int(year) if year.isdigit() else None,
            doi=doi(entry.findtext("{*}doi")),
            category=category.get("term") if category is not None else None,
        )
        hits.append(
            Hit(
                title=title or url,
                url=url,
                provider="arxiv",
                source_type="academic",
                excerpt=string(entry.findtext("{*}summary"))[:16000],
                paper=paper,
            )
        )
    return hits


def crossref(data: dict) -> list[Hit]:
    hits = []
    for row in data["message"]["items"]:
        if not isinstance(row, dict):
            continue
        title = string((row.get("title") or [""])[0])
        identifier = doi(row.get("DOI"))
        url = public_url(row.get("URL")) or (
            public_url("https://doi.org/" + identifier) if identifier else None
        )
        if not title and not url:
            continue
        authors = []
        for author in row.get("author") or []:
            name = string(author.get("name")) or clean(
                string(author.get("given")) + " " + string(author.get("family"))
            )
            if name:
                authors.append(name)
        date = row.get("published") or row.get("issued") or {}
        parts = (date.get("date-parts") or [[]])[0]
        paper = Paper(
            authors=authors,
            doi=identifier,
            year=parts[0] if parts else None,
            citations=row.get("is-referenced-by-count"),
            category=string((row.get("subject") or [""])[0]) or None,
        )
        excerpt = clean(re.sub(r"<[^>]{1,500}>", " ", string(row.get("abstract"))))
        hits.append(
            Hit(
                title=title or url,
                url=url,
                excerpt=excerpt[:16000],
                paper=paper,
                source_type="academic",
                provider="crossref",
                score=number(row.get("score")),
            )
        )
    return hits
