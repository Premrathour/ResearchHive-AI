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

## Next — Day 3, awaiting approval

Connect bounded LangGraph planning and parallel research to the session
evidence service. Retain source IDs, page numbers, chunk IDs, quotations and
provider failures. Verify claims and contradictions before report generation.
Treat every passage as untrusted. Do not treat similarity as a verdict.
