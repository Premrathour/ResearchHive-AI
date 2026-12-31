# ResearchHive AI

ResearchHive AI is a local, single-user research workspace. Choose web,
academic or PDF sources and follow eight agents through a LangGraph run.
Inspect claim checks, disagreements and original excerpts, then copy the
report, download Markdown or print it to PDF. The default local stack needs
no account, API key, hosted database, billing service or GPU.

| Page | What to try |
| --- | --- |
| `/`, `/overview` | Explore the platform, then open the dashboard for persisted counts, reports and connectivity |
| `/new` | Configure Quick or Deep research and explicitly start a run |
| `/sessions/{id}` | Inspect the graph and timeline, cancel an active run, or open a saved report and citations |
| `/history` | Filter by question, status and mode, sort, page through results and confirm deletion |
| `/knowledge` | Drop a PDF, inspect metadata and search selected passages |
| `/architecture`, `/settings` | Explore the graph, check active providers and budgets, switch themes |
| `/evaluation` | Inspect measured retrieval, verification, citation and timing summaries |

## Day 5 evaluation

From the repository root, run the three-case mock check or the repeated
24-case evaluation. See [methodology and actual results](docs/EVALUATION.md)
and [CLI options](ml/evaluation/README.md). No API keys are required.

```powershell
uv run --project apps/api --locked python scripts/evaluate.py
uv run --project apps/api --locked python scripts/evaluate.py --full --repeat 2
```

With the CPU extra installed and both models cached, use
`.\scripts\day5.ps1 Evaluate` for the local smoke and
`.\scripts\day5.ps1 Start` to serve the offline workspace.
See [Windows prerequisites and commands](docs/EVALUATION.md#windows).
The dashboard reads the latest local and mock summaries separately. Generated
artifacts stay outside Git. Mock results do not measure Qwen or BGE.

## Windows setup

Use PowerShell. Install Git, Node.js 24 LTS with npm,
and uv if missing. Reopen PowerShell after installing these tools.

```powershell
winget install --id Git.Git -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id astral-sh.uv -e
```

For a new checkout after the Day 5 branch is published, run these commands.

```powershell
git clone --branch feature/day-05-evaluation https://github.com/Premrathour/ResearchHive-AI.git
cd ResearchHive-AI
```

For an existing checkout, save any local changes first. Run from its root.

```powershell
git status --short
git fetch origin feature/day-05-evaluation:refs/remotes/origin/feature/day-05-evaluation
git switch feature/day-05-evaluation
git pull --ff-only origin feature/day-05-evaluation
```

Stop any running API and back up existing data before migration. From the
root install the locked dependencies. Merge missing settings into any
existing `.env`. Application startup never downloads model weights.

```powershell
uv python install 3.11
if (!(Test-Path .env)) { Copy-Item .env.example .env }
Push-Location apps\api
uv sync --locked
uv run --locked alembic upgrade head
Pop-Location
npm.cmd --prefix apps/web ci
```

## Start locally

For a real offline report, use the [Windows model check](#windows-model-check).
For a quick UI check without model files, use two PowerShell terminals from
the repository root. The first uses **explicit mock providers** and disables
internet search. These settings last for this terminal session.

```powershell
cd apps\api
$env:OFFLINE_MODE = "true"
$env:LLM_PROVIDER = "mock"
$env:EMBEDDING_PROVIDER = "mock"
$env:WEB_PROVIDER = "mock"
$env:ACADEMIC_PROVIDER = "mock"
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

In the second, start Next.js.

```powershell
npm.cmd --prefix apps/web run dev
```

Open `http://127.0.0.1:3000`. API docs are at `http://127.0.0.1:8000/docs`.
Use Ctrl+C to stop either server. On Linux and macOS use `npm` in place
of `npm.cmd` and forward slashes in paths. Keep both servers on loopback.
There is no authentication or tenant isolation.

## Verify

1. Check **Backend connected**. Settings shows the active model or mock label.
   **Ollama available** means that the configured model appeared in the
   daemon's model list. The [local check](#windows-model-check) exercises inference.
2. In **Knowledge Base**, upload a text PDF. Select it and search for a phrase
   from a known page. Check the page and excerpt. Image-only PDFs need OCR.
3. In **New Research**, select **Offline documents only** if not already
   enabled, choose the PDF, ask about that passage and click **Start Research**
   once. The UI creates a pending session and explicitly starts it. A saved
   pending session can be opened from history if starting fails.
4. Follow the graph and timeline. In a completed report, select a citation,
   compare the excerpt and page against the PDF and check limitations. Try
   **Markdown** and **Print / PDF** → **Save as PDF**. Check **Workflow &
   activity** for the replay. Reopen from history after a restart.
5. To test cancellation, start another run and click **Cancel research** while
   it is active. Retry a terminal session by starting a new one.

To run the full check locally, stop the web server first and run from the root.

```powershell
uv run --project apps/api --locked python scripts/check.py
```

This runs Ruff lint and formatting checks, Alembic upgrade and schema comparison,
Pytest, a mock smoke test, ESLint, TypeScript, Node tests and the Next.js build.
Checks use temporary SQLite and Qdrant storage and mock network providers. To serve the build use `npm.cmd --prefix apps/web start`
with the API running.

## Windows model check

Use the existing Qwen model and cached BGE weights. For a new machine see
[one-time setup](#offline-document-research-on-windows). Skip all downloads
for cached weights. If Ollama is already running locally, leave it running.
Otherwise start one loopback server in its own PowerShell window.

```powershell
$env:OLLAMA_HOST = "127.0.0.1:11434"
$env:OLLAMA_NO_CLOUD = "1"
ollama serve
```

From the repository root in a fresh terminal with the API stopped, run the
existing offline verifier. It creates its own PDF, session and temporary storage.

```powershell
cd apps\api
uv sync --locked --extra bge
$env:OLLAMA_BASE_URL = "http://localhost:11434"
$env:LLM_MODEL = "qwen2.5:3b"
$env:LLM_PROVIDER = "ollama"
$env:EMBEDDING_PROVIDER = "bge"
$env:EMBEDDING_DEVICE = "cpu"
$env:HF_HUB_OFFLINE = "1"
$env:OFFLINE_MODE = "true"
uv run --locked --extra bge alembic upgrade head
ollama list
uv run --locked --extra bge python -m app.research.verify_local
ollama ps
```

The check uses the real backend provider, loopback tags, text and schema calls,
a generated one-page test PDF and a temporary migrated database and vector
index. It prints the report and elapsed times and fails if a supported citation
does not resolve to the expected page and quote. Missing model files require
[CPU setup](#optional-cpu-semantic-search). No daemon is exposed to the cloud.

Start the backend in that same terminal and the web client in another at the root.

```powershell
uv run --locked --extra bge uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

```powershell
npm.cmd --prefix apps/web run dev
```

At `http://127.0.0.1:3000`, [verify one PDF run](#verify).
To allow internet research set
`$env:OFFLINE_MODE = "false"` before starting the API and explicitly select
web or academic sources. Search terms leave the device. A PDF-only run stays
local. Graph inference permits Ollama or explicit mock mode only.

| Mode | Objectives | Sources | Passages | Extra rounds | Deadline |
| --- | ---: | ---: | ---: | ---: | ---: |
| Quick | 2 | 6 | 6 | 1 | 180 s |
| Deep | 4 | 15 | 12 | 2 | 600 s |

These are limits, not measured latencies. Adjust the JSON budgets in
`.env.example`. Set `LLM_PROVIDER=mock` and `EMBEDDING_PROVIDER=mock` for an
explicit model-free PDF demonstration. Mock claims use literal excerpt matching.
See [execution flow](docs/ARCHITECTURE.md#day-3-execution) and [API](docs/API.md#execution).

## Configuration

Copy defaults from [.env.example](.env.example) into the root `.env`.
Process variables take precedence. Restart the API after changes.
The default database is `apps/api/researchhive.db`. Back it up before schema
changes. Run `uv run --locked alembic upgrade head` from `apps/api` after
pulling new migrations.

- The default LLM is Ollama at `http://localhost:11434`. Select
  `LLM_PROVIDER=mock` only for explicit fixtures. An optional OpenAI-compatible
  adapter needs `LLM_PROVIDER=openai`, `LLM_BASE_URL`, `LLM_MODEL` and
  `LLM_API_KEY`. Use only a zero-cost endpoint. It is disabled in offline mode.
- `CORS_ORIGINS` is a JSON list of exact origins. Next.js forwards `/api/v1`
  to the local API. No credential belongs in frontend environment variables.

## Knowledge Base

After upgrading from Day 1, rerun the setup commands to install dependencies
and apply migrations. Keep an existing `.env` and merge the new settings from
`.env.example`. Stop the API before backing up your SQLite file.

1. Open **Knowledge Base** and upload a text-based PDF. The default limit
   is 10 MiB and 200 pages. A second upload of identical bytes reuses the record.
2. Select a PDF and search for distinctive words from a page. Verify the page
   number, original passage and similarity. Image-only pages require OCR.
3. Restart the API, repeat the search, then remove a disposable test file.
   Deletion also removes its vectors and session references. Active or cited
   files require cancelling the run or deleting the citing session first.
4. To include saved online sources, select a session. The UI searches existing
   data only. Use [the API](docs/API.md#retrieval) to run a new provider query.

Default embeddings use **mock keyword hashing**. They demonstrate retrieval
mechanics and can collide. A score is cosine similarity, never a probability
or a claim verification verdict. The UI labels mock results. Explicit mock web and academic providers return no fixtures by default. No sample citations are generated.

### Optional CPU semantic search

From `apps/api` in PowerShell, install the CPU-only PyTorch and Sentence
Transformers extra. The synthetic smoke test uses random weights and no network.

```powershell
uv sync --locked --extra bge
uv run --locked --extra bge python -m app.rag.smoke --synthetic
```

If you choose to download the BGE model, run the following on a machine
with Hugging Face access. This populates the user's model cache once.
The API loads only locally cached weights and never downloads them on demand.

```powershell
uv run --locked --extra bge hf download BAAI/bge-small-en-v1.5 --include "*.json" --include "vocab.txt" --include "model.safetensors"
uv run --locked --extra bge python -m app.rag.smoke
$env:EMBEDDING_PROVIDER = "bge"
uv run --locked --extra bge uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Run a single API process. Local Qdrant stores data at `apps/api/.data/qdrant`.
Use distinct directories for separate databases. Changing encoder or chunk
settings selects a separate collection. Existing material is indexed on the
first relevant search. No CUDA installation or Qdrant server is required.

### Optional online research

Internet access is required for new external searches. With `OFFLINE_MODE=false`,
the web and academic search APIs and combined evidence endpoint can send your
query online. DDGS is unofficial. Respect search engine terms and restrictions.
Rate limits, CAPTCHAs or changes in result markup can interrupt it.
Only use optional providers when access is free and no paid credits are needed. A search sends the query to
the selected providers. PDF bytes stay local.

| Setting | Use |
| --- | --- |
| `WEB_PROVIDER=ddgs` | Default keyless web search using DuckDuckGo |
| `ACADEMIC_PROVIDER=free` | Default keyless arXiv and Crossref. Use `crossref` for Crossref alone |
| `WEB_PROVIDER=tavily` | Set `TAVILY_API_KEY` and choose `TAVILY_DEPTH=basic` or `advanced` |
| `ACADEMIC_PROVIDER=openalex` | Set `OPENALEX_API_KEY` for the Works API |
| `ACADEMIC_PROVIDER=arxiv` | No key. Set `ARXIV_CONTACT` to a contact email for the user agent |
| `ACADEMIC_PROVIDER=both` | OpenAlex and arXiv |
| `SEARCH_MAX_RESULTS`, `SEARCH_TIMEOUT_SECONDS`, `SEARCH_MAX_RETRIES` | Default 5 results, 12 seconds per attempt and 2 retries |

Online search hosts include `html.duckduckgo.com`, `api.crossref.org`, `api.tavily.com`, `api.openalex.org` and
`export.arxiv.org`. Keep provider HTTP debug logs disabled to protect
query parameters. See [.env.example](.env.example) for the full settings.

## Repository

| Path | Purpose |
| --- | --- |
| `apps/api` | FastAPI, database, migrations, providers and tests |
| `apps/web` | Next.js App Router, Tailwind and shadcn/ui components |
| `scripts/check.py` | Cross-platform verification |
| `ml/evaluation` | Versioned fixtures, offline evaluation and metrics |
| `docs` | [Architecture](docs/ARCHITECTURE.md), [API](docs/API.md), [decisions](docs/DECISIONS.md), [progress](docs/PROGRESS.md) |

## Offline document research on Windows

Install Ollama and cache the models once while online. The following commands
are opt-in downloads. The 3B model takes roughly 2 GB and the optional 7B
roughly 5 GB of disk space. Start with 3B.

```powershell
winget install --exact --id Ollama.Ollama
[Environment]::SetEnvironmentVariable("OLLAMA_NO_CLOUD", "1", "User")
```

Quit Ollama from the system tray, reopen PowerShell and start the local
server if the Windows app is not running it. Run only one server.

```powershell
$env:OLLAMA_HOST = "127.0.0.1:11434"
$env:OLLAMA_NO_CLOUD = "1"
ollama serve
```

Follow [CPU setup](#optional-cpu-semantic-search) through the BGE smoke test.
In a fresh PowerShell terminal at the repository root, skip the pull if
`ollama list` already shows the model. Keep the previous FastAPI process stopped.

```powershell
ollama pull qwen2.5:3b
cd apps\api
$env:OFFLINE_MODE = "true"
$env:HF_HUB_OFFLINE = "1"
$env:EMBEDDING_PROVIDER = "bge"
$env:LLM_PROVIDER = "ollama"
$env:LLM_MODEL = "qwen2.5:3b"
uv run --locked --extra bge python -m app.llm.smoke
ollama ps
uv run --locked --extra bge uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

For persistent settings copy the application variables into the root `.env`.
Keep `HF_HUB_OFFLINE` in the shell. To try 7B, first run
`ollama pull qwen2.5:7b` while online and change `LLM_MODEL` accordingly.
Use only free local models. Review model-specific license terms before redistribution.

**Hardware check.** The [Ollama Windows support table](https://docs.ollama.com/gpu)
lists RX 7600 and 7600 XT. It does not explicitly list the laptop RX 7600S.
Vulkan may provide acceleration with compatible drivers. Run `ollama ps`
immediately after inference and inspect PROCESSOR for CPU, GPU or mixed
offload. If detection fails, set `OLLAMA_CPU_ONLY=true` in `.env` and restart
FastAPI to request zero GPU layers. CPU inference can be slow on the Ryzen 7
7435HS, particularly with 7B. Reduce output length or adjust the timeout.
BGE always runs on CPU. CUDA is unnecessary.

After caching dependencies, use the production build (`npm.cmd --prefix apps/web
run build` then `npm.cmd --prefix apps/web start`). Disconnect the internet,
upload a PDF in Knowledge Base and use the local API for a single answer.
Replace the query with words from your file. The example selects the latest PDF.

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$files = Invoke-RestMethod "$api/documents"
$body = @{ query = "What does this say about storage?"; document_ids = @($files[0].id) } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$api/retrieval/offline" -ContentType "application/json" -Body $body
```

`OFFLINE_MODE=true` blocks internet search even for combined evidence requests.
The single-answer route uses local services. Use session execution for reports.
PyMuPDF is dual-licensed. Follow [AGPL obligations](https://pymupdf.readthedocs.io/en/latest/about.html#license)
for the free path and assess compatibility before sharing or serving the app.
