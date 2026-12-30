# ResearchHive AI

A local research workspace built with Next.js and FastAPI. Day 1 lets you
save a question in Quick or Deep mode, browse history and reopen a session.
Sessions stay **pending**. Neither mode runs agents, searches or generates reports.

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
Checks use temporary databases. To serve the build use `npm.cmd --prefix apps/web start`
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

## Repository

| Path | Purpose |
| --- | --- |
| `apps/api` | FastAPI, database, migrations, providers and tests |
| `apps/web` | Next.js App Router, Tailwind and shadcn/ui components |
| `scripts/check.py` | Cross-platform verification |
| `ml/evaluation` | Reserved for future evaluations |
| `docs` | [Architecture](docs/ARCHITECTURE.md), [API](docs/API.md), [decisions](docs/DECISIONS.md), [progress](docs/PROGRESS.md) |
