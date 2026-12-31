# Sprint progress

## Day 1 — Implemented

- Initialized the monorepo, lockfiles, Windows setup and local check script.
- Implemented all eight FastAPI operations, validation, CORS, structured
  request logging, OpenAPI and SQLite migration `0001` with seven tables.
- Added deterministic mock and OpenAI-compatible JSON generation with
  schema validation, usage metadata, timeouts, bounded retries and typed errors.
- Connected Next.js question submission, modes, session details, history,
  recent sessions, health, theme switching and settings to the local API.
  Knowledge Base is a navigation destination only.

### Evidence

Verified on Linux with Python 3.11.18, Node.js 24.22.3, npm 11.19.1 and uv
0.13.9. A separate clean install from both lockfiles passed the same checks.

| Check | Observed result |
| --- | --- |
| Pytest | 29 passed, no skips or failures |
| Alembic | Upgraded to head, repeat upgrade and schema check passed |
| Ruff | Lint and format checks passed |
| Provider | Mock smoke passed. HTTP transport tests covered success, usage, auth, invalid JSON shape, throttling, 5xx and timeout behavior |
| Web | ESLint, TypeScript, production build, production start and development start passed |
| Chromium | Created a Deep session through the UI and reopened the same pending UUID from history after stopping and restarting FastAPI. Mobile navigation and light/dark switching passed |

Run the [README checks](../README.md#verify) to reproduce. Browser checks were
performed separately from the check script using an isolated smoke database
for test submissions. No paid or live inference was attempted. Windows commands
were documented but have not been executed on Windows. npm warns that ESLint 9
is deprecated. The React, import and accessibility lint plugins still declare
ESLint 9 compatibility and do not yet declare ESLint 10 support.

## Day 2 — Retrieval implemented

- Added Tavily, OpenAlex and arXiv adapters, opt-in provider configuration,
  normalized session sources, PDF ingestion, token-aware chunking, CPU and mock
  encoders, persistent local Qdrant and ranked passage retrieval.
- Extended the Knowledge Base with upload, status, document selection,
  session scope, evidence cards and confirmed deletion. No agents run.
- Migrations `0002` and `0003` add the library, provider metadata and PDF
  references. The Day 1 checkpoint is `dcfb00c` on `feature/day-02-rag-pipeline`.

### Verification

| Check | Observed result |
| --- | --- |
| Pytest | 57 passed, including all 29 Day 1 tests and a populated migration from revision 0001 |
| Fresh Python environment | Locked install, Ruff lint and format, Alembic upgrade and schema comparison, Pytest and mock LLM smoke passed |
| Web | ESLint, TypeScript and production build passed |
| Chromium | Uploaded a two-page PDF, checked duplicate detection, selected it, found the page 2 passage, checked mobile width, reloaded and deleted the file through Next.js and FastAPI |
| Persistence | Real SQLite and on-disk Qdrant used with isolated paths. Restart, scope, dimension mismatch, batch indexing and delete checks passed |
| Optional CPU extra | PyTorch 2.12.1+cpu with no CUDA runtime. Sentence Transformers 5.7.0 synthetic check passed with 19 chunks and 384-dimensional normalized vectors |

### Boundaries

- Automated provider tests use intercepted HTTP and offline fixtures. No live
  search keys were available. No paid calls or live model inference took place.
- The cloud proxy returned HTTP 403 for the Hugging Face model configuration.
  Pretrained BGE weights were unavailable. The random CPU fixture checks wiring
  only. The default mock encoder uses token overlap. Neither validates semantic
  quality. See [Windows setup](INSTALLATION.md).
- Tested on Linux. Windows instructions remain unexecuted. OCR, multi-process
  Qdrant access, authentication and public hosting remain out of scope.

## Day 2 amendment — Zero-cost local-first architecture

- Default model provider is loopback Ollama with Qwen 2.5 3B or optional 7B.
  The offline PDF answer API requires Ollama plus cached CPU BGE. The default
  lightweight library still labels keyword hashing as mock. Offline mode blocks
  web and academic requests. No real provider silently falls back to fixtures.
- Keyless online defaults are DDGS 9.16.3 and parallel arXiv/Crossref. Existing
  Tavily, OpenAlex and OpenAI-compatible adapters are optional, free use only.
- 68 tests passed including 11 new local-first cases. Ruff, migration check,
  mock LLM smoke, ESLint, TypeScript and Next production build passed.
  External search and Ollama traffic were simulated. Real local inference
  remains unverified because this environment lacks Ollama and pretrained
  weights. No paid calls, model downloads or CUDA installation.
- The Ollama Windows list omits the RX 7600S. Verify actual offload on the
  target laptop with `ollama ps`. See README for installation and CPU fallback.
- Future phases must keep all core features free and avoid hosted LangSmith.

## Focused Ollama verification

- Laptop (owner verified) — Qwen 2.5 3B, 100% GPU, 2.2 GB loaded,
  4,096-token context. Direct generation and GET /api/tags worked.
- Cloud backend — GET /api/v1/config returned ollama and qwen2.5:3b.
  The factory selected OllamaProvider with no API key and the loopback
  URL http://localhost:11434. No external LLM credentials or charges are required.
- One live generate_text call and one live generate_json call with Greeting
  were attempted with retries disabled. Both raised network errors before
  inference. Cloud localhost refused the tags request and cannot reach the
  laptop daemon. No fallback, installation or download occurred.
- Six focused configuration and mocked provider tests passed, four unrelated
  tests deselected. No adapter defect identified. Day 3 planning can proceed,
  but live backend generation and schema validation remain unconfirmed.

Run in PowerShell from apps/api on the Ollama laptop with this adapter installed.

```powershell
@'
import asyncio
from app.config import Settings
from app.llm import OllamaProvider, get_provider
from app.llm.smoke import Greeting

async def verify():
    cfg = Settings(llm_max_retries=0, llm_api_key=None)
    provider = get_provider(cfg)
    assert isinstance(provider, OllamaProvider) and cfg.llm_model == "qwen2.5:3b"
    text = await provider.generate_text("Reply with only the word ready.")
    assert text.strip()
    print(text)
    result = await provider.generate_json("Return JSON with message set to ready.", Greeting)
    assert result.output.message == "ready"
    print(result.model_dump_json())

asyncio.run(verify())
'@ | .\.venv\Scripts\python.exe -
```

## Day 3 — Local multi-agent engine

- Added a local LangGraph supervisor, structured planner, parallel selected
  web, academic and document agents, analysis, verification and deterministic
  report generation. Bounded follow-ups use pre-retrieval vocabulary. No
  internet search occurs for a PDF-only session.
- Alembic `0004` persists run timing, partial outcomes, cancellation, verification
  status and evidence locators. The lifespan runner prevents duplicate starts
  and marks interrupted runs failed on restart.
- Added start, status, cancel, sources, claims, evidence, report and replayable
  event streaming APIs. The session page selects sources, displays progress,
  follows citations to quotes and shows limitations. No automatic execution.

### Verification

- Pre-change suite passed all 68 tests. Final run passed **88 tests** in
  28.72 seconds. Ruff lint and formatting, mock provider smoke, ESLint,
  TypeScript and Next.js production build passed. Tests use temporary SQLite and local
  Qdrant. They cover controlled parallel retrieval, duplicate text, unsupported
  citations, conflicting evidence, offline PDF scope, bounded loops, timeout
  recovery, cancellation, SSE replay, injection attempts and regression cases.
- Alembic reached head, downgraded to `0003` and upgraded again in an isolated
  database. Schema comparison passed. A populated legacy migration preserved
  citations. The example environment loaded both budget profiles.
- Linux Chromium with the production Next.js server and FastAPI uploaded a
  two-page PDF, ran Deep research with mock models, received SSE, opened the
  cited second page excerpt, reloaded the report and passed a 390px width check.
  A slow mock search exposed Next.js gzip buffering. After setting
  `Cache-Control: no-store, no-transform`, Chromium displayed the web agent
  start before search returned and received the cancellation event. The PDF
  flow passed again.
- Ollama protocol calls in the Windows verifier were intercepted for automated
  testing. The cloud did not access the laptop, run pretrained BGE or test
  real local inference. No live search or paid service was called. No model
  was downloaded. The owner-reported GPU observation remains separate.
- Run the [Windows check](EVALUATION.md#windows)
  on the model host. Review the actual wording as well as the citation check.

## Day 4 — Research dashboard

- Added the landing page, Overview, New Research, History, Knowledge Base,
  Agent Architecture, Settings and a session workspace with responsive
  navigation, dark and light themes, local fonts and real backend status.
- A single explicit submission creates a session and starts the selected
  tools. The session page replays SSE events into React Flow and a timeline.
  It supports cancellation, warning messages and partial reports. Citations
  open the original quote, source, page and linked claim verdicts. Reports
  support copying, Markdown downloads and browser print-to-PDF.
- Added read-only provider and budget fields and an optional model-presence
  probe to the existing retrieval configuration endpoint. No graph, database
  or retrieval algorithm changes were required.

### Verification

- Linux checks passed. Pytest passed 91 tests in 32.54 seconds, including
  three intercepted loopback status cases. Ruff, Alembic upgrade and schema
  comparison, mock provider smoke, ESLint, TypeScript, six Node tests and the
  Next.js production build passed. Node reported a non-blocking module type
  warning while loading the TypeScript tests.
- Chromium exercised the production UI, FastAPI, SQLite, local Qdrant,
  PyMuPDF and LangGraph with deterministic mock inference, embeddings and
  search. Tested invalid and duplicate uploads, drag-and-drop, a selected
  PDF search, Deep submission, citation navigation to page 2, Markdown copy
  and download, browser PDF output, themes, history filters and pagination.
  The report and 22 saved events reopened after a server restart.
- A delayed mock search allowed testing live parallel agents. The browser
  recovered from an interrupted SSE connection and its event count matched
  the persisted events before and after cancellation. Confirmed deletion,
  a loading skeleton, a forced 503 and successful retry.
- Browser runs covered 1440px desktop and 390px mobile. Additional checks
  at 320px and 768px found a narrow landing header overflow. After the fix,
  all eight screens fit both widths. The frontend checks passed again.
- Windows, pretrained BGE, live web providers and the laptop's Ollama daemon
  were outside this cloud test. No models were downloaded or paid APIs used.
  Follow the [Windows check](EVALUATION.md#windows) for real inference.

## Day 5 — Evaluation and integration

- Added the project-specific 24-case corpus, controlled keyword, Qdrant,
  verification and architecture experiments, local profiling and a read-only
  Evaluation page. Windows entry points are in [Evaluation](EVALUATION.md).
- Rejected foreign browser writes, restricted CORS to loopback and bounded
  standalone offline prompts. Cached completed index IDs with invalidation.
  The same mock queries gave warm vector medians of 6.50 ms before and
  4.29 ms after this change. The rankings and graph claims matched.
- Baseline passed 91 backend tests. The complete check passed 113 Pytest
  tests, six Node tests, Ruff lint and format, Alembic upgrade and schema
  comparison, mock smoke, ESLint, TypeScript and production build. A separate
  backend rerun after the verifier CLI update also passed all 113 tests.
  No failed or skipped automated tests. Added CI because this checkout had
  no workflow. Parsed its YAML and ran checks and the mock smoke locally.
  [Hosted Day 5 run](https://github.com/Premrathour/ResearchHive-AI/actions/runs/53027069394) subsequently passed.
- Linux Chromium with the production build and real API covered a two-page
  PDF, Deep submission, citation navigation, Markdown and print exports,
  history, duplicate uploads, deletion, cancellation, SSE recovery, a 503
  retry and responsive layouts. Injected four duplicate frames into a replay
  with 22 persisted events. The UI retained 22 entries. Controlled HTML in
  the saved-report response stayed inert. Dashboard values matched the mock
  summary and real inference showed Not Yet Evaluated.
- The repeated mock evaluation completed 290 measurements with zero errors
  or dependency skips. The fixture verifier missed all contradictions.
  All 144 graph references resolved. The graph and single RAG mock both
  failed exact answer-set matching on every case. See [measured results](EVALUATION.md#observed-results--linux-mock-run).
- No live providers, laptop access, PowerShell execution, pretrained BGE,
  GPU tests or real inference in the cloud. No new model downloads. Run
  the local checks before publishing any model quality or latency claims.

## Day 6 — Candidate preparation

- Branched from a109ebc after confirming all earlier commits are ancestors.
  Added root Windows launchers, offline defaults, token-budget validation,
  managed service ownership, archived evaluations, optional Docker packaging,
  Node 24 actions, a mock screenshot gallery and portfolio materials.
- Linux base install from the lock, Ruff and Alembic upgrade/schema checks
  passed. Pytest passed **120 tests** with zero failures and skips. Mock
  provider smoke, ESLint, TypeScript, **6 Node tests** and Next production
  build passed. Node warned about module type inference for agents.ts.
- Real SQLite, Qdrant, PyMuPDF and LangGraph with mock models and providers
  passed desktop and mobile Chromium checks. Covered duplicate and invalid
  uploads, citations, copy, Markdown, print, SSE interruption and deduplication,
  inert HTML, cancellation, 503 recovery, deletion, history and dashboard.
  After supervisor shutdown and restart the report retained its page 2
  citation and all 22 saved events. Ten demo captures are in [assets](assets/README.md).
- Mock smoke completed 19 measurements over three cases and the extra
  mixed-source exercise with zero errors or skipped executions. Day 5
  repeated mock artifacts were preserved.
- Static PowerShell grammar and entry-point checks passed. Compose validation
  and Dockerfile build checks passed with no warnings. Images were not built
  or run. A scratch context export confirmed both build allowlists excluded runtime data. See [dependency review](SECURITY.md#dependency-checks) for registry
  limits and changes to the CPU extra.
- **Pending** Windows setup and process control, updated CPU runtime, real
  Ollama and BGE inference, real evaluation, licensing and publication
  approval. No public deployment, live research, model pulls or paid calls.
  Follow the [release gates](RELEASE_CHECKLIST.md) after Day 6.
