# ResearchHive evaluation CLI

Run from the repository root with Python 3.11 and the locked API environment.
There is no hosted grader or online dataset. The default command uses mock
providers. No evaluation switches to mock mode after an inference error.

```powershell
uv run --project apps/api --locked python scripts/evaluate.py
uv run --project apps/api --locked python scripts/evaluate.py --full --repeat 2 --k 3 5 10
```

For local models use [the Windows commands](../../docs/EVALUATION.md#windows).
With the CPU extra and cached weights installed, the direct Python equivalent is

```powershell
apps\api\.venv\Scripts\python.exe scripts\evaluate.py --mode local --suite all
```

| Option | Effect |
| --- | --- |
| `--mode mock` or `--mode local` | Deterministic fixtures or local Qwen and CPU BGE |
| `--suite retrieval` | Keyword and Qdrant on identical pages. No LLM |
| `--suite verify` | Verification Agent on fixed evidence. No retrieval or embedding calls |
| `--suite compare` | Direct, single RAG and full graph, sequentially |
| `--suite all` | All of the above plus a mock-only combined branch timing check |
| `--full` | All 24 cases. Default smoke uses RH01–RH03, one of each verdict |
| `--repeat N` | 1–10 passes in fixed case order. Repeats share one index |
| `--k 3 5 10` | Rank once to the largest requested K, then score prefixes |
| `--output PATH` | Replace the default results root, useful for archiving runs |

Each execution replaces the latest files in `results/<mode>/`. Use distinct
output roots for separate experiments. Avoid simultaneous writers. The
dashboard reads the default location. Restarting the app preserves the files.

- `results.json` includes case IDs, rankings, predictions, emitted claims,
  review locators, error codes, timings and usage. Inspect results alongside
  [the fixed labels and pages](datasets/custom-v1.json).
- `summary.json` holds only aggregate measurements and configuration.
- `summary.csv` contains per-trial scores, with one row per K for ranking.
- Null denotes an undefined or unavailable value. An execution error or
  skipped dependency yields a nonzero exit. Inspect the reason before retrying.
  A wrong prediction is an evaluation result, not a program failure.

`dataset.py` validates references and generates reproducible PDF bytes.
`engine.py` uses the real parser, SQL models, index, verifier and graph.
`metrics.py` scores saved results independently. `run.py` owns the experiment
loop. For definitions, limitations and observed failures see
[Evaluation](../../docs/EVALUATION.md).
