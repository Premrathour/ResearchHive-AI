# Evaluation and reproducibility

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

Complete [Setup](INSTALLATION.md) first. For measurements stop ResearchHive,
leave the local daemon running and double-click **Test.bat** once per choice.
It delegates to `scripts/day5.ps1` with local qwen2.5:3b, localhost port 11434,
CPU BGE, offline mode, one model slot and 4096 context tokens. It never pulls
weights. The owner's earlier direct Ollama GPU observation is separate from
a measured backend run.

| Menu | Action | Expected evidence |
| --- | --- | --- |
| 1 | Environment | Python 3.11, CPU Torch, tokenizer and 384-dimensional embedding checks |
| 2 | Ollama | Model appears in local tags |
| 3 | Generation | Separate backend text and structured JSON checks |
| 4 | Pdf | Temporary generated PDF, real graph, report, page and quote checks |
| 5 | Retrieval | Compare keyword and BGE rankings |
| 6 | Verification | Claim verdicts on fixed passages |
| 7 | Compare | Direct, single RAG and graph |
| 8 | Evaluate | All three smoke cases across methods |
| 9 | Evaluate with Full | Optional 24 cases after confirmation. Can take hours on a 3B model |

Options 5–9 write `ml/evaluation/results/local/` and first copy previous
local results to `ml/evaluation/results/archive/<timestamp>/local/`.
Review `summary.json`, `summary.csv` and `results.json` together. Check
timestamps and exit status before interpreting results. A failed launch can
leave the previous summary visible. Restart the workspace to view Evaluation.
Never run concurrent writers. For repeated trials, use the optional
`./scripts/day5.ps1 Evaluate -Full -Repeat 2` in a dedicated PowerShell
session if local policy permits. See the [CLI reference](../ml/evaluation/README.md)
for output roots and parameters. Older development start instructions are
superseded by the managed launcher.

## Three separate records

1. **Software checks** are listed in [Progress](PROGRESS.md). They exercise
   behavior with isolated data and fixtures.
2. **Deterministic mock results** below characterize wiring, scoring and failure
   modes. The Day 6 smoke used a separate output root and produced 19
   measurements without errors or skips. It did not replace the full run.
3. **Real Qwen and BGE results remain pending.** After local validation,
   preserve the raw directory, source SHA, dataset hash, Python, torch,
   Ollama version, model digest, quantization, `ollama ps` observation,
   hardware, execution date and launch options. Match each result to its
   case and evidence, including RH02 and RH17. Record all errors and skips.
   Add a separate dated real-results table here with K, denominators, sample
   counts, verifier confusion matrix, citation validity, exact success,
   warm median and p95. Label smoke versus full. Only then replace the
   pending README row with a link and selected observed numbers. Keep mock
   results labelled and never extrapolate three questions to the full dataset.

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
