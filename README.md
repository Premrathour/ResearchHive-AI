# ResearchHive AI

A single-user research workspace built with Next.js and FastAPI. Save
questions, browse history, ingest PDFs, search local passages, and retrieve
web and academic evidence by API. Sessions stay **pending** until Day 3.
No agents or report generation run automatically.

## Windows setup

Use PowerShell from the repository root. Install Git, Node.js 24 LTS with npm,
and uv if missing. Reopen PowerShell after installing these tools.

```powershell
winget install --id Git.Git -e
winget install --id OpenJS.NodeJS.LTS -e
winget install --id astral-sh.uv -e
```

The API uses Python 3.11. No GPU, Docker or API key is needed.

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

Open two PowerShell terminals at the repository root. In the first, start the API.

```powershell
cd apps\api
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-access-log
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

1. Check that the header says **Backend connected**. In Settings confirm
   that the provider is Mock.
2. Pick an example or type a question, select Deep and click **Create session**.
   Check the saved question, mode and Pending status.
3. Stop and restart the API using the same command. Reload Research History
   and reopen the session. The session URL should be unchanged.
4. In Swagger UI, check the events endpoint for that UUID. Expect `[]`.

To run the full check locally, stop the web server first and run from the root.

```powershell
uv run --project apps/api --locked python scripts/check.py
```

This runs Ruff lint and formatting checks, Alembic upgrade and schema comparison,
Pytest, a mock smoke test, ESLint, TypeScript and the Next.js production build.
Checks use temporary SQLite and Qdrant storage and mock network providers. To serve the build use `npm.cmd --prefix apps/web start`
with the API running.

## Configuration

Copy defaults from [.env.example](.env.example) into the root `.env`.
Process variables take precedence. Restart the API after changes.
The default database is `apps/api/researchhive.db`. Back it up before schema
changes. Run `uv run --locked alembic upgrade head` from `apps/api` after
pulling new migrations.

- Keep `LLM_PROVIDER=mock` for deterministic offline responses. From `apps/api`
  run `uv run --locked python -m app.llm.smoke`.
- For an OpenAI-compatible Chat Completions endpoint supporting JSON mode,
  set `LLM_PROVIDER=openai`, `LLM_BASE_URL` (including the API version),
  `LLM_MODEL` and `LLM_API_KEY` on the API server only. Never commit credentials.
  Only after approving potential charges, run
  `uv run --locked python -m app.llm.smoke --allow-live`. A missing key
  prevents startup in openai mode. Errors never trigger a mock fallback.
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
   Deletion also removes its vectors and session references.
4. To include saved online sources, select a session. The UI searches existing
   data only. Use [the API](docs/API.md#retrieval) to run a new provider query.

Default embeddings use **mock keyword hashing**. They demonstrate retrieval
mechanics and can collide. A score is cosine similarity, never a probability
or a claim verification verdict. The UI labels mock results. Both search
providers default to empty offline fixtures. No sample citations are generated.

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

Set provider names and credentials in the root `.env`, then restart FastAPI.
Only opt in after reviewing quotas and charges. A search sends the query to
the selected providers. PDF bytes stay local.

| Setting | Use |
| --- | --- |
| `WEB_PROVIDER=tavily` | Set `TAVILY_API_KEY` and choose `TAVILY_DEPTH=basic` or `advanced` |
| `ACADEMIC_PROVIDER=openalex` | Set `OPENALEX_API_KEY` for the Works API |
| `ACADEMIC_PROVIDER=arxiv` | No key. Set `ARXIV_CONTACT` to a contact email for the user agent |
| `ACADEMIC_PROVIDER=both` | Enable both academic providers |
| `SEARCH_MAX_RESULTS`, `SEARCH_TIMEOUT_SECONDS`, `SEARCH_MAX_RETRIES` | Default 5 results, 12 seconds per attempt and 2 retries |

Outbound hostnames are `api.tavily.com`, `api.openalex.org` and
`export.arxiv.org`. Keep provider HTTP debug logs disabled to protect
query parameters. See [.env.example](.env.example) for the full settings.

## Repository

| Path | Purpose |
| --- | --- |
| `apps/api` | FastAPI, database, migrations, providers and tests |
| `apps/web` | Next.js App Router, Tailwind and shadcn/ui components |
| `scripts/check.py` | Cross-platform verification |
| `ml/evaluation` | Reserved for future evaluations |
| `docs` | [Architecture](docs/ARCHITECTURE.md), [API](docs/API.md), [decisions](docs/DECISIONS.md), [progress](docs/PROGRESS.md) |
