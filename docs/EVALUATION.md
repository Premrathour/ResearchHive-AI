# Day 5 evaluation

## Scope

`researchhive-custom-v1` is a small project-specific synthetic dataset.
Four fictional six-page PDFs describe stations, reservoirs, trials and field
notes. The corpus, queries and hand-authored reference labels live in one
[reviewable file](../ml/evaluation/datasets/custom-v1.json). No independent
human adjudication or external benchmark sampling has been performed.
Each page fits one chunk. A locator such as `field:3` denotes page 3.
These cases do not measure long-document behavior or open-web accuracy.

There are 24 questions covering direct facts, multiple documents, multi-hop
chains, conflicts, unsupported statements, insufficient information, page
references, untrusted instructions and ambiguity. The 24 claim checks include
9 supported, 8 contradicted and 7 insufficient cases. Each check provides
the candidate and fixed evidence only. Expected verdicts, findings, conflict
locators and page labels stay outside model prompts. Inspect RH02 and RH17
for competing reports and RH10 for a near-match with a different quantity.

## Windows

Use a dedicated PowerShell window at the repository root. Keep Ollama on
loopback with the existing `qwen2.5:3b`. Use the existing CPU BGE cache. No
step pulls a model or needs API credentials. The target laptop has a Ryzen
7 7435HS and Radeon RX 7600S. The owner previously observed full GPU offload.
No laptop measurements were taken in the cloud.

If dependencies are missing or the locks changed, install them first.

```powershell
uv sync --project apps/api --locked --extra bge
npm.cmd --prefix apps/web ci
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```

If Ollama is stopped, run these in a separate window.

```powershell
$env:OLLAMA_HOST='127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD='1'
ollama serve
```

Run these commands individually. The first checks the Python environment,
CPU embeddings and tokenizer. The next checks the local tags list. Generation
tests text and structured JSON through the backend. Pdf also runs a temporary
offline graph and checks the page, quote and supported claim.

```powershell
.\scripts\day5.ps1 Environment
.\scripts\day5.ps1 Ollama
.\scripts\day5.ps1 Generation
.\scripts\day5.ps1 Pdf
ollama ps
```

For a three-case smoke across all methods run `Evaluate` once. The individual
suites are alternatives for isolating problems. Only the latest suite for each
mode appears on the dashboard. Archive results before starting another suite.

```powershell
.\scripts\day5.ps1 Retrieval -Full
.\scripts\day5.ps1 Verification
.\scripts\day5.ps1 Compare
.\scripts\day5.ps1 Evaluate
```

Optional extended evaluation, followed by application startup:

```powershell
.\scripts\day5.ps1 Evaluate -Full -Repeat 2
.\scripts\day5.ps1 Start
```

Start applies migrations, opens Next.js in a separate window and serves one
FastAPI worker. Stop both with Ctrl+C. Visit `http://127.0.0.1:3000/evaluation`.
Use the [CLI](../ml/evaluation/README.md) for custom output folders.
The PowerShell process sets offline variables for this session. Keep private
documents out of evaluation. Stop existing servers before startup and back
up your database before migrations.

- Missing model or network error — check `ollama list`, loopback availability
  and the configured tag. No fallback is used.
- Missing encoder — check the CPU extra and cached weights. Follow the
  [opt-in setup](../README.md#optional-cpu-semantic-search) only if needed.
- Errors or partial results — inspect per-case status, warnings and usage.
  Start with smoke mode. Check each supported conclusion manually. A missing
  summary appears as **Not Yet Evaluated**.
- If script execution is restricted, use the documented Python commands
  directly under the existing virtual environment. Follow local policy.

## Methodology

- A fresh temporary SQLite schema and local Qdrant store isolate each run.
  Generate the PDFs, parse them in the normal worker and compare extracted
  text to the corpus. Fixed order and PDF IDs, temperature 0 and evaluation
  seed 42 reduce variation. Dataset SHA-256 normalizes line endings. Local
  models, runtimes and hardware may still produce different results.
- **Retrieval** compares distinct case-folded word overlap (ties by locator)
  with the existing filtered Qdrant search. Both see every page. The ranking
  experiment disables the similarity cutoff. K ranges from 1 to 24. Precision
  is distinct relevant hits divided by K. Recall divides by all relevant pages.
  Hit rate averages any-hit indicators. MRR averages reciprocal first relevant
  rank, with zero for a miss. RH07 and RH23 have no relevant page and are
  excluded from these four means. They remain in answer evaluation.
- **Verification** calls the existing agent with labelled claim-evidence
  inputs, independent of the ranker. Rows of the matrix are actual verdicts,
  columns predicted. Accuracy is the diagonal share. Class precision and recall
  divide true positives by predicted and actual class counts respectively.
  F1 is their harmonic mean, with zero for undefined class scores. Macro F1
  averages the three classes. False support counts non-supported gold labels
  marked supported. A failed call never becomes a correct abstention.
- **Architecture** uses the same questions and, for retrieval methods, the
  same four PDFs. Direct asks Qwen for up to three facts from memory. Single
  RAG retrieves up to three pages and generates once. The actual LangGraph
  workflow plans one objective, retrieves, analyzes, verifies and writes a
  report. It allows six sources, three passages, one possible follow-up and
  180 seconds. Both retrieval approaches use the normal 0.2 cutoff. Each
  Qwen call uses 4,096 context tokens, 512 output tokens, one slot, a 90 s
  timeout and one transport retry. Graph and single extraction allow one JSON
  repair. The graph can make more calls. Direct has no evidence to cite.
- **Answer scoring** compares normalized exact sentences to expected findings
  and reports recall. Empty targets require abstention. Disputed empty targets
  also require an explicit matching conflict. Only the graph emits a separate
  conflict verdict, which limits cross-method comparability. Exact task success
  requires the full finding set and no extra assertions. Literal support is the
  fraction of asserted claims matching the first sentence of a linked page.
  Its complement is an unmatched-claim proxy. These rules can miss paraphrases,
  accept irrelevant quotations or miss a bad synthesis. Multi-hop scoring
  checks the required facts rather than reasoning quality. Review `claims`,
  `review`, `votes` and the labelled pages side by side.
- **Citation audit** checks distinct inline and reference labels, source
  ownership, claim IDs, quote, chunk and PDF page against the selected pool
  and saved mappings. Coverage counts supported claims with valid supporting
  links. Mapping completeness counts all claims with at least one valid link.
  Unresolved verdicts, missing sources/pages, invalid labels and supported
  assertions lacking a valid supporting mapping are counted separately.
  Single RAG validates returned passage indices. Direct has no reference rate.
  Rates with no denominator are null and excluded from means. Structural
  validity cannot establish entailment.
- **Profiling** records wall time, per-stage intervals, logical generation
  calls including repairs, HTTP attempts, available prompt/output token counts,
  source, passage and repeat-round counts. Usage covers replies with provider
  counts only. Fresh index setup is separate from first execution per method
  and subsequent warm calls. A first call does not imply a cold Ollama daemon.
  Report median and nearest-rank p95. Nested and parallel times overlap.
  Graph time includes SQL and audit overhead. The separate combined mock
  exercise times web and academic branches without external traffic.

## Observed results · Linux mock run

Command from the repository root:

```sh
uv run --project apps/api --locked python scripts/evaluate.py --mode mock --full --repeat 2
```

The cloud run used Python 3.11.18, mock lexical embeddings, deterministic
generation and controlled search fixtures. Two passes over 24 cases, six
methods per case and two mixed-source timing exercises gave **290 completed
measurements**, zero execution errors and zero skipped executions.
Repeats are not additional independent labels. Each retrieval score has 44
observations from 22 questions with gold pages. The two no-page cases were
still run for latency and recorded with null ranking scores.

| Method | K | Precision | Recall | MRR | Hit rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Keyword | 3 | .455 | .909 | .856 | 1.000 |
| Keyword | 5 | .300 | .977 | .856 | 1.000 |
| Keyword | 10 | .155 | 1.000 | .856 | 1.000 |
| Mock hashing + Qdrant | 3 | .424 | .818 | .735 | .909 |
| Mock hashing + Qdrant | 5 | .291 | .955 | .758 | 1.000 |
| Mock hashing + Qdrant | 10 | .155 | 1.000 | .758 | 1.000 |

RH06 and RH09 missed all correct pages at K=3 with mock hashing. Both
methods missed the second required page on several multi-hop questions.
Expanding K helped recall and diluted precision. CPU BGE remains unmeasured.

| Actual / predicted | Supported | Contradicted | Insufficient | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Supported | 18 | 0 | 0 | .818 | 1 | .900 |
| Contradicted | 4 | 0 | 12 | 0 | 0 | 0 |
| Insufficient | 0 | 0 | 14 | .538 | 1 | .700 |

The fixture verifier achieved 32/48 decisions correct and macro F1 .533.
Literal substring matching cannot detect conflict. RH02 and RH17 received
false support on both passes. Inspect these by hand first on the laptop.

| Architecture | Finding score | Exact success | Literal support | Validity | Calls/run | First ms | Warm median ms | Warm p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Direct fixture | .250 | .250 | — | — | 1 | .14 | .13 | .34 |
| Single RAG fixture | .500 | 0 | 1 | 1 | 1 | 3.36 | 5.47 | 11.01 |
| Graph fixture | .500 | 0 | 1 | 1 | 4.96 | 209.35 | 188.90 | 404.06 |

Each method has one first and 47 warm samples. The direct mock always abstains,
so its successes are the six unanswerable cases per pass. Retrieval mocks
copy first sentences even when irrelevant. Extra claims prevented exact task
success. All 144 graph references across 48 reports resolved, with no invalid
IDs, missing source or missing page. Structural claim coverage and mapping
completeness were 1.0, but expected-page recall was .75. This illustrates why
traceability alone is inadequate. Mock providers report no token counts.

Fresh schema, four PDFs and index initialization took 1,339.45 ms in one run.
Graph stage medians across 48 runs were 7.63 ms for planning, 5.34 ms for
PDF retrieval, .086 ms for query embedding, 1.76 ms for vector search,
5.24 ms for analysis, 5.14 ms for verification and 12.98 ms for report saving.
The two combined fixture runs had median web and academic branch times of
23.74 and 39.00 ms. They include scheduling overhead and no internet calls.

The same experiment before and after caching completed index IDs gave
warm mock vector retrieval medians of 6.50 and 4.29 ms (47 each). Rankings,
claims and verifier predictions matched in the two runs. Shared CPU load and
file caching can affect timing. No real inference speedup is established.

## Security and limits

Test data covered injected PDF/web instructions, foreign form origins,
invalid URLs, path-like filenames, oversized and encrypted PDFs, invalid
citations, log redaction and inert report HTML. CORS origins are loopback
only. Foreign browser writes are rejected before parsing. Keep Next.js,
FastAPI and Ollama on loopback. Origin checks do not authenticate local
clients or defend a publicly exposed application. PDF parsing uses a bounded
subprocess, not an OS sandbox. Online searches send the query to providers.
Never run this evaluation on private PDFs. Local code can change summary
files. The dashboard is a convenience view, not a signed audit trail.

There were no live Qwen, BGE or external provider tests in this cloud run.
Windows scripts require on-device execution. No superiority, hardware
utilization or production readiness claim follows from these results.
