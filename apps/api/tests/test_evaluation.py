import argparse
import asyncio
import json

import pytest
from ml.evaluation import metrics
from ml.evaluation.dataset import load
from ml.evaluation.engine import Lab
from ml.evaluation.run import run

from app.llm.base import ProviderError


def test_curated_cases():
    dataset, signature = load()
    assert len(signature) == 64 and len(dataset.cases) == len(dataset.pages) == 24
    assert len({c.category for c in dataset.cases}) == 9
    for case in dataset.cases:
        for page, text in zip(case.expected_citations, case.expected_findings, strict=True):
            assert text in dataset.pages[page]


def test_known_ranking_and_confusion():
    assert metrics.retrieval(["x", "a", "a"], ["a", "b"], 3) == {
        "hit_rate": 1,
        "rr": 0.5,
        "precision": 1 / 3,
        "recall": 0.5,
    }
    assert metrics.retrieval(["x"], [], 1)["rr"] is None
    s, c, u = metrics.LABELS
    result = metrics.classification([(s, s), (c, s), (u, u)])
    assert result["matrix"] == [[1, 0, 0], [1, 0, 0], [0, 0, 1]]
    assert result["false_supports"] == 1 and result["accuracy"] == 2 / 3
    assert result["macro_f1"] == pytest.approx(5 / 9)
    assert metrics.distribution([1, 2, 10]) == {"n": 3, "median": 2, "p95": 10}


@pytest.mark.parametrize(
    "field", ["source_id", "page_number", "chunk_id", "claim_id", "quote", "citation"]
)
def test_forged_citation(field):
    registry = {
        "E1": {"source_id": "s", "page_number": 2, "chunk_id": "q", "quote": "fact", "pdf": True}
    }
    mapping = {**registry["E1"], "claim_id": "c", "citation": "E1", "stance": "supports"}
    md = "fact [E1]\n## References\n[E1] original"
    claims = {"c": "supported"}
    assert metrics.audit(md, claims, [mapping], registry)["validity"] == 1
    mapping[field] = "forged"
    audit = metrics.audit(md, claims, [mapping], registry)
    assert audit["validity"] == 0 and audit["unsupported_claims"] == 1
    assert audit["claim_coverage"] == 0 and audit["invalid"] >= 1
    if field == "page_number":
        assert audit["missing_pages"] == 1
    if field == "source_id":
        assert audit["missing_sources"] == 1


def test_zero_references_and_unsupported():
    assert metrics.audit("", {}, [], {})["validity"] is None
    case = load()[0].cases[0]
    wrong = metrics.answer(
        case, [{"text": "Solar panels are obsolete.", "refs": ["ridge:1"]}], load()[0].pages
    )
    assert wrong["unsupported_rate"] == 1 and wrong["correctness"] == 0


def test_mock_cli(tmp_path):
    options = argparse.Namespace(
        mode="mock", full=False, k=[3, 5], suite="all", output=tmp_path, repeat=1
    )
    assert asyncio.run(run(options, tmp_path)) == 0
    data = json.loads((tmp_path / "mock/results.json").read_text())
    assert data["samples"] == 19 and data["errors"] == 0 and data["verification"]["n"] == 3
    assert data["methods"]["graph"]["invalid"] == 0
    assert data["methods"]["graph"]["prompt_tokens"] is None
    assert {"web", "academic", "pdf"} <= data["methods"]["combined_fixture"]["stages_ms"].keys()
    assert (tmp_path / "mock/summary.csv").is_file()


def test_unavailable_is_not_an_abstention(tmp_path, monkeypatch):
    async def fail(*args):
        raise ProviderError("model_not_found")

    monkeypatch.setattr(Lab, "verify", fail)
    opts = argparse.Namespace(
        mode="local", full=False, k=[3], suite="verify", output=tmp_path, repeat=1
    )
    assert asyncio.run(run(opts, tmp_path)) == 1
    data = json.loads((tmp_path / "local/results.json").read_text())
    assert data["errors"] == 1 and data["skipped"] == 2 and "verification" not in data
