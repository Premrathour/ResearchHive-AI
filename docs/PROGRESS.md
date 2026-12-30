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
  quality. See [Windows setup](../README.md#optional-cpu-semantic-search).
- Tested on Linux. Windows instructions remain unexecuted. OCR, multi-process
  Qdrant access, authentication and public hosting remain out of scope.

## Next — Day 3, awaiting approval

Connect bounded LangGraph planning and parallel research to the session
evidence service. Retain source IDs, page numbers, chunk IDs, quotations and
provider failures. Verify claims and contradictions before report generation.
Treat every passage as untrusted. Do not treat similarity as a verdict.
