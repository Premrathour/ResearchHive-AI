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

## Next — Day 2, awaiting approval

Add Tavily, OpenAlex and arXiv adapters, PyMuPDF ingestion, CPU-compatible
BGE embeddings and local Qdrant retrieval. Preserve source IDs, page numbers
and URLs for later evidence checks. Use offline fixtures and treat all fetched
content as untrusted. Keep sessions pending until Day 3 orchestration.
