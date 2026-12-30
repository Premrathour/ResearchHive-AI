"""The model proposes findings. Only this renderer can issue report citations."""

import re
from uuid import UUID

from app.rag.schemas import Passage
from app.rag.search import public_url
from app.research.state import Finding, ResearchState

CITATION = re.compile(r"\[E(\d+)\]")


def plain(text: str) -> str:
    # Single-line inert Markdown. Exclude characters that could mint more references.
    text = " ".join(text.split()).translate(str.maketrans("[]<>", "（）‹›"))
    return re.sub(r"([\\`*_#|~])", r"\\\1", text)


def validate_citations(markdown: str, expected: set[int]) -> None:
    body, separator, references = markdown.rpartition("\n## References\n")
    used = set(CITATION.findall(body))
    listed = CITATION.findall(references)
    if (
        not separator
        or used != {str(n) for n in expected}
        or set(listed) != used
        or len(listed) != len(used)
    ):
        raise ValueError("Unresolved or unused citation")


def validate_links(
    state: ResearchState, pool: dict[int, Passage], source_ids: set[UUID]
) -> set[int]:
    expected = set()
    for finding in [*state["verified"], *state["contradicted"], *state["insufficient"]]:
        votes = finding.assessment
        if (
            finding.verdict == "supported"
            and (not votes.supports or votes.contradicts)
            or finding.verdict == "contradicted"
            and not votes.contradicts
            or finding.verdict == "insufficient_evidence"
            and (votes.supports or votes.contradicts)
        ):
            raise ValueError("Verdict lacks matching evidence")
        for number in votes.supports + votes.contradicts:
            p = pool.get(number)
            if (
                not p
                or p.source_id not in source_ids
                or p.session_id != state["session_id"]
                or state["evidence"].get(number) != p.chunk_id
                or not p.text.strip()
            ):
                raise ValueError("Unknown citation or source")
            expected.add(number)
    return expected


def markers(refs: list[int]) -> str:
    return " ".join(f"[E{i}]" for i in refs)


def supported_line(finding: Finding) -> str:
    return f"- {plain(finding.text)} {markers(finding.assessment.supports)}"


def render(
    state: ResearchState, pool: dict[int, Passage], source_ids: set[UUID], runtime: str
) -> str:
    expected = validate_links(state, pool, source_ids)
    facts = [supported_line(f) for f in state["verified"]]
    conflicts = []
    for item in state["contradicted"]:
        votes = item.assessment
        support = f" Support {markers(votes.supports)}." if votes.supports else ""
        conflicts.append(
            f"- Disputed claim — {plain(item.text)}. Counterevidence "
            f"{markers(votes.contradicts)}.{support}"
        )
    limits = [f"- {plain(s)}" for s in state["warnings"] + state["errors"]]
    limits.append("- Verification estimates support in selected excerpts. Check original sources.")
    gaps = [f"- Unresolved — {plain(c.text)}" for c in state["insufficient"]]
    gaps.extend(f"- {plain(gap)}" for gap in state["gaps"])
    refs = []
    for i in sorted(expected):
        p = pool[i]
        location = f"p. {p.page_number}" if p.page_number else public_url(p.url) or "No public URL"
        refs.append(
            f"- [E{i}] {plain(p.title)} · {plain(location)} · {plain(p.provider)} "
            f"· chunk {p.chunk_id}"
        )
    details = []
    for item in state["verified"]:
        n = item.assessment.supports[0]
        details.append(f"- {plain(item.text)} — excerpt “{plain(pool[n].text[:240])}” [E{n}]")
    empty = "The available evidence does not support a factual conclusion."
    sections = {
        "Research question": [plain(state["question"])],
        "Executive summary": facts[:2] or [empty],
        "Research methodology": [
            f"{state['mode'].value.capitalize()} research · {runtime} · "
            f"{', '.join(state['source_types'])}. {len(state['sources'])} sources, "
            f"{len(pool)} selected passages, {state['iteration']} additional rounds.",
            *[f"- {plain(t.objective)}" for t in state["objectives"]],
        ],
        "Key findings": facts or ["No supported findings."],
        "Detailed analysis": details or ["No passage passed the support check."],
        "Evidence-supported conclusions": facts or [empty],
        "Contradictions and limitations": conflicts + limits,
        "Unanswered questions": gaps
        or (
            ["No further gaps identified within this search."]
            if facts
            else [plain(state["question"])]
        ),
        "References": refs or ["No evidence cited."],
    }
    markdown = "# Research report\n" + "".join(
        f"\n## {name}\n\n" + "\n".join(rows) + "\n" for name, rows in sections.items()
    )
    validate_citations(markdown, expected)
    return markdown
