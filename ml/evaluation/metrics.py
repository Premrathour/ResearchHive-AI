"""Deterministic scores. Never ask a generator to grade its own answers."""

import math
import re
from collections import Counter
from statistics import mean, median

from .dataset import LABELS, Case


def ratio(n: int, d: int) -> float | None:
    return n / d if d else None


def distribution(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "median": None, "p95": None}
    return {
        "n": len(values),
        "median": median(values),
        "p95": sorted(values)[math.ceil(0.95 * len(values)) - 1],
    }


def average(rows: list[dict], key: str) -> float | None:
    values = [r[key] for r in rows if r.get(key) is not None]
    return mean(values) if values else None


def retrieval(ranking: list[str], relevant: list[str], k: int) -> dict:
    if k < 1:
        raise ValueError("K must be positive")
    gold = set(relevant)
    if not gold:
        return dict.fromkeys(["precision", "recall", "hit_rate", "rr"])
    top = ranking[:k]
    hits = len(set(top) & gold)
    return dict(
        precision=hits / k,
        recall=hits / len(gold),
        hit_rate=int(hits > 0),
        rr=next((1 / i for i, x in enumerate(top, 1) if x in gold), 0),
    )


def classification(pairs: list[tuple[str, str]]) -> dict:
    matrix = [[0] * len(LABELS) for _ in LABELS]
    for truth, pred in pairs:
        matrix[LABELS.index(truth)][LABELS.index(pred)] += 1
    scores = {}
    for i, label in enumerate(LABELS):
        tp = matrix[i][i]
        actual = sum(matrix[i])
        predicted = sum(row[i] for row in matrix)
        scores[label] = {
            "precision": ratio(tp, predicted) or 0,
            "recall": ratio(tp, actual) or 0,
            "f1": ratio(2 * tp, predicted + actual) or 0,
            "n": actual,
        }
    return dict(
        n=len(pairs),
        labels=LABELS,
        matrix=matrix,
        classes=scores,
        accuracy=ratio(sum(x == y for x, y in pairs), len(pairs)),
        macro_f1=mean(v["f1"] for v in scores.values()) if pairs else None,
        false_supports=sum(row[0] for row in matrix[1:]),
    )


def audit(
    markdown: str, claims: dict[str, str], links: list[dict], registry: dict[str, dict]
) -> dict:
    """Validate saved mappings against selected source/chunk tuples and printed labels."""
    body, _, refs = markdown.rpartition("\n## References\n")
    inline = set(re.findall(r"\[(E\d+)\]", body))
    listed = Counter(re.findall(r"\[(E\d+)\]", refs))
    cited = inline | set(listed) | {m["citation"] for m in links}
    missing_sources = missing_pages = 0
    valid = set()
    bad = set()
    for link in links:
        tag = link["citation"]
        row = registry.get(tag)
        if not row or not row["source_id"] or link["source_id"] != row["source_id"]:
            missing_sources += 1
            bad.add(tag)
            continue
        if row["pdf"] and (not link["page_number"] or link["page_number"] != row["page_number"]):
            missing_pages += 1
            bad.add(tag)
        if (
            link["claim_id"] not in claims
            or not row["chunk_id"]
            or link["chunk_id"] != row["chunk_id"]
            or link["quote"] != row["quote"]
            or tag not in inline
            or listed[tag] != 1
        ):
            bad.add(tag)
        valid.add(tag)
    valid -= bad
    factual = {key for key, v in claims.items() if v == "supported"}
    mapped = {m["claim_id"] for m in links if m["citation"] in valid}
    backed = {m["claim_id"] for m in links if m["citation"] in valid and m["stance"] == "supports"}
    return {
        "references": len(cited),
        "valid_references": len(valid),
        "invalid": len(cited - valid),
        "validity": ratio(len(valid), len(cited)),
        "missing_sources": missing_sources,
        "missing_pages": missing_pages,
        "claim_coverage": ratio(len(backed & factual), len(factual)),
        "mapping_completeness": ratio(len(mapped), len(claims)),
        "unsupported_claims": len(factual - backed),
        "unresolved": sum(v == "insufficient_evidence" for v in claims.values()),
        "valid_tags": sorted(valid),
    }


def normalized(text: str) -> str:
    return " ".join(text.casefold().split()).rstrip(".")


def answer(case: Case, claims: list[dict], pages: dict[str, str], disputed: bool = False) -> dict:
    # Strict extractive proxy. A paraphrase may fail. Leave text and evidence for review.
    gold = {normalized(t) for t in case.expected_findings}
    predicted = {normalized(c["text"]) for c in claims}
    correct = ratio(len(gold & predicted), len(gold))
    if not gold:
        correct = float(not predicted and (not case.conflicts or disputed))
    supported = 0
    locators = set()
    for c in claims:
        evidence = [
            ref
            for ref in c["refs"]
            if ref in pages and normalized(c["text"]) == normalized(pages[ref].split(". ")[0])
        ]
        supported += int(bool(evidence))
        locators.update(evidence)
    coverage = ratio(
        len(set(case.expected_citations) & locators), len(set(case.expected_citations))
    )
    return {
        "correctness": correct,
        "expected_page_recall": coverage,
        "task_success": int(correct == 1 and predicted == gold),
        "supported_rate": ratio(supported, len(claims)),
        "unsupported_rate": ratio(len(claims) - supported, len(claims)),
        "unmatched_claims": len(claims) - supported,
        "assertions": len(claims),
    }
