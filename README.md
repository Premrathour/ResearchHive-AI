# ResearchHive AI

**Follow a research claim back to its source.** ResearchHive turns a question
and a selection of PDFs or online sources into an inspectable report on one
computer. Open a citation to see the quotation, page and verification decision.
Review disagreements and missing evidence before using any finding.

[Windows setup](docs/INSTALLATION.md) · [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Evaluation](docs/EVALUATION.md) · [Release notes](docs/RELEASE_NOTES.md)

> **v1.0.0-rc.1 proposed** · Single-user local MVP. Linux regression checks and
> fixture evaluation passed execution checks. Windows installation, real
> backend inference, pretrained BGE and real quality measurements are pending.
> No stable release or public service.

![ResearchHive citation dialog with a synthetic page 2 excerpt and mock verdict](docs/assets/05-evidence.png)

*Demo data throughout the [screenshot gallery](docs/assets/README.md).
These are actual Chromium captures with deterministic providers.*

## Why build this?

A fluent answer can hide an irrelevant citation. ResearchHive keeps the
intermediate decisions visible. A researcher chooses allowed sources, watches
each task and can check the exact passage behind a statement. The default
profile runs on cached models without an API key, subscription or GPU requirement.

| Capability | Implementation |
| --- | --- |
| Plan and search | Quick or Deep mode, parallel selected PDF, web and academic branches, bounded follow-ups |
| Retrieve evidence | Page-aware chunking, normalized CPU BGE vectors, filtered local cosine search and deduplication |
| Check claims | Separate support, contradiction and insufficient evidence, with session-owned citation IDs |
| Inspect a run | React Flow, replayable server-sent events, cancellation, partial reports and saved history |
| Export and evaluate | Markdown, browser print-to-PDF and a local dashboard comparing direct generation, single RAG and the graph |

| Workflow replay · mock | Research history · mock |
| --- | --- |
| [![Completed document branch](docs/assets/06-workflow.png)](docs/assets/06-workflow.png) | [![Research history](docs/assets/08-history.png)](docs/assets/08-history.png) |

## Architecture

```mermaid
flowchart LR
  B[Browser] --> N[Next.js and React Flow]
  N -->|JSON and SSE| A[FastAPI]
  A --> G[LangGraph supervisor]
  G --> P[Planner]
  P --> F[Enabled research agents]
  F -->|PDF passages| V[CPU BGE and local Qdrant]
  F -->|optional queries| W[Web and academic providers]
  W --> V
  V --> J[Aggregate and rank]
  J --> X[Analysis and verification]
  X -->|gap within budget| G
  G -->|finish| R[Validated Markdown report]
  P & X --> O[Loopback Ollama and Qwen]
  A & R --> D[(SQLite)]
```

**Eight agents and a deterministic join.** The supervisor schedules a planner,
web, academic and document branches, analysis, verification and reporting.
Only permitted branches run. A gap can trigger another retrieval round.
Quick allows one extra round in 180 seconds, Deep allows two in 600 seconds.
These are limits. [Execution diagrams and database design](docs/ARCHITECTURE.md).

**RAG.** PyMuPDF extracts text by page. Chunks reserve special tokens inside
the 512-token target with 64-token overlap. BGE encodes 384-dimensional
vectors. Query scope, threshold and deduplication determine the passages
available to analysis. Original excerpts remain attached to their source.

**Verification.** The model proposes claims and passage IDs in structured
JSON. A separate check weighs support and conflict. Python checks ownership,
stance, chunk identity and labels before saving a report. A valid citation
can still point to weak evidence. Inspect the quote yourself.

## Windows quick start

Use the [candidate archive or explicit branch](docs/INSTALLATION.md).
Extract first. Prerequisites are Git, Python 3.11, uv, Node 24 LTS with npm
and local Ollama with `qwen2.5:3b`. Keep the existing model.

1. Double-click **Setup.bat**. It preserves `.env`, installs locked dependencies,
   offers the one-time BGE download if missing, builds the UI and migrates SQLite.
2. Double-click **Start.bat**. Wait for [the workspace](http://127.0.0.1:3000).
3. Open **Knowledge Base** and upload a non-sensitive text PDF. In **New
   Research**, select offline documents and that file. Ask a question with
   an answer on a known page. Start once, follow the workflow, then open a
   citation and compare its quote and page. Reopen the report from History.
4. Use **Stop.bat** before backups and **Test.bat** for the [local checks](docs/EVALUATION.md#windows).

The optional [Docker profile](docs/DEPLOYMENT.md#optional-docker-target)
requires verified host loopback networking and a model-only cache. Start with
`docker compose config --quiet`. Follow the preflight before running
`docker compose up -d --wait`. Docker runtime validation is pending.

## Configuration

Setup copies [.env.example](.env.example) to the root only when absent.
Process variables win. Restart after changes. Existing files may differ.

| Setting | Fresh setup |
| --- | --- |
| `OFFLINE_MODE=true` | Blocks internet research. Choose false explicitly for online queries |
| `LLM_PROVIDER=ollama`, `LLM_MODEL=qwen2.5:3b` | Loopback `http://localhost:11434`. Optional cached 7B. `OLLAMA_CPU_ONLY=true` requests CPU |
| `LLM_CONTEXT_TOKENS=4096`, `LLM_MAX_TOKENS=512` | One model slot, bounded timeouts and retries |
| `EMBEDDING_PROVIDER=bge` | CPU Sentence Transformers with cached BAAI/bge-small-en-v1.5 |
| `RETRIEVAL_TOP_K=5`, `MIN_SIMILARITY=0.2` | Standalone search defaults. Cosine similarity is a ranking score |
| `DATABASE_URL`, `QDRANT_PATH` | `apps/api/researchhive.db` and `apps/api/.data/qdrant` |
| `WEB_PROVIDER=ddgs`, `ACADEMIC_PROVIDER=free` | Optional internet search through unofficial DDGS and arXiv/Crossref |
| `CORS_ORIGINS` | Exact loopback origins only. Keep secrets on the server |

DDGS can be blocked or rate limited. Respect provider terms. Optional
Tavily and OpenAlex require their respective keys and free access. The
optional OpenAI-compatible adapter is separate from graph execution.
No paid fallback. Use explicit `mock` providers for controlled tests.
[Interactive API](http://127.0.0.1:8000/docs) · [Routes and examples](docs/API.md).

## Verify

| Evidence | Observed |
| --- | --- |
| Linux software checks | 120 Pytest and 6 Node tests passed. Ruff, schema check, ESLint, TypeScript, production build and Chromium flows passed |
| Mock evaluation smoke | 3 cases, 19 measurements, 0 errors and 0 skipped |
| Repeated mock experiment | 24 synthetic cases × 2, 290 measurements. Keyword recall@3 .909 vs mock hashing .818. Literal verifier 32/48 correct, macro F1 .533 |
| Citation audit in that experiment | 144/144 graph references resolved. Graph exact finding-set success 0/48. Literal verifier missed every contradiction |
| Real Qwen and pretrained BGE | **Pending** on Windows. No real accuracy, latency or comparative advantage established |

The [evaluation guide](docs/EVALUATION.md) defines denominators, baselines,
dataset limitations and how to record real results. Run from the root with
servers stopped. Use an isolated environment so tests preserve the BGE install.

```powershell
npm.cmd --prefix apps/web ci --no-audit
$env:UV_PROJECT_ENVIRONMENT = "$env:TEMP\researchhive-checks"
uv run --project apps/api --locked python scripts/check.py
uv run --project apps/api --locked python scripts/evaluate.py --mode mock --output "$env:TEMP\researchhive-smoke"
Remove-Item Env:UV_PROJECT_ENVIRONMENT
```

## Repository and stack

| Path | Contents |
| --- | --- |
| `apps/web` | Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, SWR and React Flow |
| `apps/api` | FastAPI, Python 3.11, Pydantic, SQLAlchemy, Alembic, LangGraph, retrieval and tests |
| `ml/evaluation` | [Synthetic dataset, scoring and profiling CLI](ml/evaluation/README.md) |
| `scripts` | Windows launchers, regression checks and evaluation runner |
| `docs` | [Design decisions](docs/DECISIONS.md), [progress](docs/PROGRESS.md), [portfolio](docs/portfolio/RESUME.md) and [release checklist](docs/RELEASE_CHECKLIST.md) |

## Boundaries and next steps

No authentication, tenant isolation, automatic OCR or durable in-flight
recovery. Local files contain plaintext research. Model output and internet
content can be wrong or manipulative. Use one API process and keep services
on loopback. Read [security](docs/SECURITY.md), [backup instructions](docs/DEPLOYMENT.md#backup-and-restore)
and [troubleshooting](docs/TROUBLESHOOTING.md). The [roadmap](docs/ROADMAP.md)
starts with hardware validation and failure analysis.

**Author** [Premrathour](https://github.com/Premrathour) · AI/ML engineering portfolio.
No project license has been selected. Review [third-party terms](THIRD_PARTY_NOTICES.md)
before redistribution, particularly PyMuPDF and model licenses.
