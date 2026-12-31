"""Run the versioned local benchmark. See scripts/evaluate.py."""

import argparse
import asyncio
import csv
import json
import platform
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from app.llm.base import ProviderError
from app.profiling import capture, timed

from . import metrics
from .dataset import Case, load
from .engine import Lab, settings

RESULTS = Path(__file__).parent / "results"
MEASURES = (
    "correctness",
    "task_success",
    "supported_rate",
    "unsupported_rate",
    "expected_page_recall",
    "validity",
    "claim_coverage",
    "mapping_completeness",
    "llm_calls",
    "prompt_tokens",
    "output_tokens",
    "iterations",
    "sources",
    "evidence",
)
COUNTS = (
    "references",
    "invalid",
    "missing_sources",
    "missing_pages",
    "unsupported_claims",
    "unresolved",
    "unmatched_claims",
    "assertions",
)


def aggregate(rows: list[dict]) -> dict:
    ok = [r for r in rows if r["status"] == "ok"]
    summary = {
        "samples": len(ok),
        "errors": sum(r["status"] == "error" for r in rows),
        "skipped": sum(r["status"] == "skipped" for r in rows),
        "retrieval": [],
        "methods": {},
    }
    for method in dict.fromkeys(r["method"] for r in ok):
        selected = [r for r in ok if r["method"] == method]
        if "ranking" in selected[0]:
            for k in selected[0]["scores"]:
                scores = [r["scores"][k] for r in selected if r["scores"][k]["rr"] is not None]
                summary["retrieval"].append(
                    {
                        "method": method,
                        "k": k,
                        "n": len(scores),
                        **{
                            key: metrics.average(scores, key)
                            for key in ("precision", "recall", "hit_rate", "rr")
                        },
                    }
                )
        if method == "verify":
            summary["verification"] = metrics.classification(
                [(r["truth"], r["prediction"]) for r in selected]
            )
        summary["methods"][method] = {
            **{key: metrics.average(selected, key) for key in MEASURES},
            **{key: sum(r[key] for r in selected) for key in COUNTS if key in selected[0]},
            "partial": sum(bool(r.get("partial")) for r in selected),
            "latency_ms": {
                phase: metrics.distribution(
                    [r["ms"] for r in selected if r["phase"] == phase or phase == "all"]
                )
                for phase in ("first", "warm", "all")
            },
            "stages_ms": {
                stage: metrics.distribution(
                    [r["stages_ms"][stage] for r in selected if stage in r["stages_ms"]]
                )
                for stage in sorted({s for r in selected for s in r["stages_ms"]})
            },
        }
    for score in summary["retrieval"]:
        score["mrr"] = score.pop("rr")
    return summary


def write(folder: Path, meta: dict, rows: list[dict]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    summary = {**meta, **aggregate(rows)}
    for name, value in (("results", {**summary, "rows": rows}), ("summary", summary)):
        target = folder / (name + ".json")
        temp = target.with_suffix(".tmp")
        temp.write_text(
            json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf8"
        )
        temp.replace(target)
    with (folder / "summary.csv").open("w", newline="", encoding="utf8") as f:
        fields = [
            "dataset",
            "mode",
            "case",
            "method",
            "repeat",
            "status",
            "reason",
            "phase",
            "ms",
            "truth",
            "prediction",
            "k",
            "precision",
            "recall",
            "hit_rate",
            "rr",
            *MEASURES,
            *COUNTS,
        ]
        writer = csv.DictWriter(f, fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            for k, scores in row.get("scores", {"": {}}).items():
                writer.writerow(
                    {**row, "dataset": meta["dataset"], "mode": meta["mode"], "k": k, **scores}
                )


async def evaluate(lab: Lab, case: Case, method: str, ks: list[int]) -> dict:
    if method in ("keyword", "mock_vector", "bge"):
        ranking = lab.rank(case, method, max(ks))
        return {
            "ranking": ranking,
            "scores": {k: metrics.retrieval(ranking, case.relevant, k) for k in ks},
            "relevance_skip": None if case.relevant else "No gold pages",
        }
    if method == "verify":
        return {"truth": case.label, **await lab.verify(case)}
    if method == "direct":
        return await lab.direct(case)
    if method == "single":
        return await lab.single(case)
    return await lab.graph(case, method == "combined_fixture")


def error_code(exc: Exception) -> str:
    return exc.code if isinstance(exc, ProviderError) else type(exc).__name__


async def run(args: argparse.Namespace, root: Path) -> int:
    data, digest = load()
    cfg = settings(root, args.mode)
    cases = data.cases if args.full else data.cases[:3]
    ks = sorted(set(args.k))
    if min(ks) < 1 or max(ks) > min(len(data.pages), 50):
        raise SystemExit("K must be between one and the corpus size")
    methods = []
    if args.suite in ("retrieval", "all"):
        methods.extend(["keyword", "bge" if args.mode == "local" else "mock_vector"])
    if args.suite in ("verify", "all"):
        methods.append("verify")
    if args.suite in ("compare", "all"):
        methods.extend(["direct", "single", "graph"])
    if args.mode == "mock" and args.suite == "all":
        methods.append("combined_fixture")
    folder = (args.output or RESULTS) / args.mode
    meta = {
        "dataset": data.version,
        "sha256": digest,
        "seed": 42,
        "timestamp": datetime.now(UTC).isoformat(),
        "python": platform.python_version(),
        "os": platform.system(),
        "mode": args.mode,
        "suite": args.suite,
        "cases": len(cases),
        "corpus_pages": len(data.pages),
        "repeat": args.repeat,
        "model": cfg.llm_model if args.mode == "local" else "deterministic fixtures",
        "encoder": cfg.embedding_model if args.mode == "local" else "mock keyword hashing",
        "budget": cfg.quick_budget.model_dump(),
        "context": cfg.llm_context_tokens,
        "output_tokens": cfg.llm_max_tokens,
        "concurrency": cfg.llm_concurrency,
        "threshold": cfg.min_similarity,
        "ranking_threshold": -1,
        "k": ks,
        "temperature": 0,
        "chunk_size": cfg.chunk_size,
        "chunk_overlap": cfg.chunk_overlap,
        "embedding_device": cfg.embedding_device,
        "embedding_batch_size": cfg.embedding_batch_size,
        "timeout": cfg.llm_timeout_seconds,
        "retries": cfg.llm_max_retries,
        "cpu_only": cfg.ollama_cpu_only,
    }
    rows = []
    lab = Lab(cfg, data)
    try:
        try:
            with capture() as profile:
                with timed("setup"):
                    lab.prepare(index=args.suite != "verify")
            meta["cold_setup_ms"] = profile.result()["stages_ms"]
        except Exception as exc:
            code = error_code(exc)
            write(
                folder,
                meta,
                [
                    dict(case=c.id, method=m, status="skipped", reason="setup failed")
                    for c in cases
                    for m in methods
                ]
                + [dict(case="-", method="setup", status="error", reason=code)],
            )
            print(
                "Setup failed",
                code,
                "Check CPU extra and cached BGE weights."
                if code == "IndexUnavailable"
                else "Check the fixture PDF and temporary storage.",
            )
            return 1
        seen = set()
        unavailable = None
        for attempt in range(args.repeat):
            for case in cases:
                for method in methods:
                    if method == "combined_fixture" and case != cases[0]:
                        continue
                    row = {
                        "method": method,
                        "case": case.id,
                        "repeat": attempt + 1,
                        "category": case.category,
                        "phase": "warm" if method in seen else "first",
                    }
                    if unavailable and method in ("verify", "single", "graph", "direct"):
                        rows.append({**row, "status": "skipped", "reason": unavailable})
                        continue
                    seen.add(method)
                    with capture() as profile:
                        start = perf_counter()
                        try:
                            async with asyncio.timeout(cfg.quick_budget.seconds + 5):
                                result = await evaluate(lab, case, method, ks)
                            row.update(result)
                            row["status"] = "ok"
                            if result.get("invalid"):
                                row["task_success"] = 0
                            if any(
                                "unavailable" in w
                                or "Incomplete verification" in w
                                or "Time budget" in w
                                for w in result.get("warnings", [])
                            ):
                                row.update(
                                    status="error",
                                    reason="incomplete execution",
                                )
                        except Exception as exc:
                            row.update(status="error", reason=error_code(exc))
                            if row["reason"] in ("network", "model_not_found"):
                                unavailable = row["reason"]
                        row["ms"] = round((perf_counter() - start) * 1000, 3)
                        row.update(profile.result())
                    rows.append(row)
                    print(
                        case.id,
                        method,
                        row["status"],
                        row.get("reason", ""),
                        row["ms"],
                        "ms",
                        flush=True,
                    )
    finally:
        lab.close()
    write(folder, meta, rows)
    print("Artifacts", folder)
    return int(
        any(r["status"] != "ok" or (r["method"] == "graph" and r.get("invalid")) for r in rows)
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["mock", "local"], default="mock")
    parser.add_argument("--full", action="store_true", help="Use all 24 cases instead of 3")
    parser.add_argument("--suite", choices=["all", "retrieval", "verify", "compare"], default="all")
    parser.add_argument("--repeat", type=int, choices=range(1, 11), default=1)
    parser.add_argument("--k", type=int, nargs="+", default=[3, 5, 10])
    parser.add_argument("--output", type=Path)
    with TemporaryDirectory() as tmp:
        return asyncio.run(run(parser.parse_args(), Path(tmp)))
