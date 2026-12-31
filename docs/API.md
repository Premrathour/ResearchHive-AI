# HTTP API

Base URL `http://127.0.0.1:8000/api/v1`. Interactive docs at `/docs` and the
OpenAPI schema at `/openapi.json` on the same server. Send JSON request bodies
with `Content-Type: application/json`.

| Method and relative path | Success |
| --- | --- |
| GET `/health` | 200, `{"status":"ok","database":"connected"}` after a session table query |
| GET `/config` | 200, provider, model and available modes. No key or private URL |
| POST `/research/sessions` | 201, saved session with status `pending` |
| GET `/research/sessions` | 200, array in newest-first order |
| GET `/research/sessions/{session_id}` | 200, saved session |
| PATCH `/research/sessions/{session_id}` | 200, updated pending session |
| DELETE `/research/sessions/{session_id}` | 204, no body. Permanently removes associated records |
| GET `/research/sessions/{session_id}/events` | 200, chronological JSON array. Empty for new sessions |

Session IDs are UUIDs. Both lists accept `limit` (1–100, default 50) and
`offset` (0–2147483647, default 0). Timestamp ties use UUID order.
The JSON event history remains available alongside SSE replay.

POST requires `question`, trimmed to 1–2000 characters without NUL. Optional
`mode` is `quick` (default) or `deep`. PATCH takes at least one of these
fields. Nulls, unknown fields and client-supplied status are rejected.
A session response includes `id`, `question`, `mode`, `status`, `created_at`
and `updated_at`. An event includes `id`, `session_id`, `agent`, `event_type`,
`message` and both timestamps.

## Release profile

After native startup, check `GET /health` directly and through
`http://127.0.0.1:3000/api/v1/health`. Fresh setup uses offline Ollama and
CPU BGE. Read `/config` and `/retrieval/config` for the effective settings.
Keep all API clients on a trusted machine. No authentication is provided.
Foreign browser writes return 403. The evaluation dashboard reads local
files server-side and has no public evaluation API.

## PowerShell example

This creates one local session and reads it back.

```powershell
$base = "http://127.0.0.1:8000/api/v1/research/sessions"
$body = @{ question = "How are solar panels recycled?"; mode = "deep" } | ConvertTo-Json
$item = Invoke-RestMethod -Method Post -Uri $base -ContentType "application/json" -Body $body
Invoke-RestMethod "$base/$($item.id)"
Invoke-RestMethod "$base/$($item.id)/events"
```

## Errors

```json
{"error":{"code":"not_found","message":"Research session not found"}}
```

Expect 404 for an unknown UUID, 409 for editing a non-pending session,
422 for invalid data or malformed IDs, 503 on failed database readiness and
500 for an unexpected failure. Match `X-Request-ID` to JSON logs. Health
does not call any LLM.

## Retrieval

All routes use the same `/api/v1` prefix. Uploads use multipart form data.
The remaining POST operations use JSON.

| Method and relative path | Behavior |
| --- | --- |
| POST `/search/web` | Run the configured web provider and save normalized session sources |
| POST `/search/academic` | Run configured academic providers and save papers |
| POST `/documents` | Multipart field `file`, PDF name and MIME type. 201 new, 200 duplicate |
| GET `/documents` | Metadata list, newest first |
| GET `/documents/{document_id}` | Metadata including status and OCR pages |
| DELETE `/documents/{document_id}` | Remove PDF, references and vectors. 204 |
| DELETE `/research/sessions/{session_id}/sources/{source_id}` | Remove a session source. 204 |
| GET `/retrieval/config` | Embedding provider/model, PDF size limit, offline flag, active search providers, Quick and Deep budgets and optional Ollama status |
| POST `/retrieval/search` | Search local documents and saved sources without network access |
| POST `/research/sessions/{session_id}/evidence` | Fetch configured providers, index available sources and return ranked passages |

### Search providers

Send `session_id`, `query` and optional `limit` (1–20, capped by
`SEARCH_MAX_RESULTS`). Queries are trimmed and whitespace normalized.
Tavily receives up to 400 characters. arXiv receives up to 24 quoted terms.
Results contain `sources` and a `providers` status map. Each source has
`id`, `session_id`, `title`, `url`, `excerpt`, `source_type`, `provider`,
`retrieved_at`, `score` and `details`. Paper details include available
authors, year, DOI, citations and category. The excerpt holds the abstract.

Inspect provider status even on HTTP 200. A partial response keeps usable data.
Statuses include `offline`, `no_results`, `ok`, `mock`, `missing_or_invalid_key`, `authentication`,
`rate_limited`, `timeout`, `network`, `invalid_response`, `rejected`,
`response_too_large` and `unavailable`. The explicit mock has no fixtures.

### Local and combined retrieval

```json
{
  "query": "grid storage",
  "source_types": ["pdf"],
  "top_k": 5,
  "min_similarity": 0.2
}
```

- Only `query` is required. Filters default to all types (`pdf`, `web`,
  `academic`). Top-k accepts 1–50 and similarity accepts −1 to 1.
- For local search, optionally include `session_id`. Without a session,
  search covers the PDF library. With a session, only its saved sources and
  explicitly selected PDFs are eligible. Pass `document_ids` as up to 100 UUIDs.
  An empty list excludes PDFs. Missing selected IDs return 404.
- The combined endpoint takes the session UUID in the path. It also queries
  online providers for requested web and academic types when configured.
  Use `source_types: ["pdf"]` for document-only research.
- Responses contain `providers`, `embedding_provider`, `insufficient_evidence`
  and `evidence`. Each passage includes original text, cosine similarity, title,
  URL if available, provider, retrieval time, details, source type and ID,
  session ID, document ID, 1-based page number, 0-based page chunk index and
  stable chunk ID. In library-only searches the PDF source ID is the document ID.
  In a session it references an actual session-owned source.
- `insufficient_evidence: true` means no eligible passage cleared the threshold.
  Index or encoder unavailability returns 503. Missing BGE weights never select mock mode.

### PDF example in PowerShell

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$pdf = curl.exe -fsS -F "file=@paper.pdf;type=application/pdf" "$api/documents" | ConvertFrom-Json
$body = @{ query = "grid storage"; document_ids = @($pdf.id) } | ConvertTo-Json
Invoke-RestMethod -Method Post "$api/retrieval/search" -ContentType "application/json" -Body $body
```

`GET /retrieval/config?check_ollama=true` asks the backend to check the
configured loopback daemon's `/api/tags` with a two-second deadline. The
`ollama_status` value is `available`, `missing_model` or `unreachable`.
It is null if the probe was omitted or another LLM is selected. No
generation runs. Model presence alone does not verify inference quality.

Processing completes within the upload request. Status is `ready`, `empty`
or `needs_ocr`. Mixed PDFs expose `ocr_pages` alongside searchable text.
Upload errors include 411 for missing Content-Length, 413 for oversized files,
415 for invalid type, and 422 for invalid, encrypted or over-budget PDFs.

### Offline document question

`POST /api/v1/retrieval/offline` accepts `query` and 1–100 `document_ids`.
It retrieves up to three PDF passages, then sends bounded excerpts to local
Ollama. Returns the retrieval fields plus `llm_model` and `answer`. A null
answer means no passage passed the threshold. Responses are unverified.
A 409 indicates the required Ollama/BGE configuration is missing. A 503
indicates an unavailable index, model or local inference failure.

Default internet providers are DDGS and arXiv plus Crossref. With
`OFFLINE_MODE=true` each requested internet provider returns status `offline`.
The local search and offline answer routes never call internet providers.

## Execution

Append these paths to `/api/v1/research/sessions/{session_id}`.

| Method and path | Result |
| --- | --- |
| POST `/start` | 202, claims a pending session and schedules one run |
| GET `/status` | Session plus `started_at`, `finished_at`, `partial`, tasks and execution metadata |
| POST `/cancel` | 200, stops a running session |
| GET `/events/stream` | SSE history followed by live events while running |
| GET `/events` | Existing paginated JSON event history |
| GET `/sources` | Session source snapshots, provider metadata and optional PDF ID |
| GET `/claims` | Claim IDs, text and verification verdicts |
| GET `/evidence` | Claim/source mappings, original quotes, stance, page, chunk and citation |
| GET `/report` | Persisted Markdown, or 404 before a report exists |

`POST /evidence` still runs Day 2 retrieval. It is distinct from reading mappings.
For start, pass nonempty, unique `source_types` drawn from `web`, `academic`
and `pdf`. Include ready `document_ids` exactly when selecting PDF. Offline
mode accepts only PDF. Online example body is `{"source_types":["web","academic"]}`.

```powershell
$api = "http://127.0.0.1:8000/api/v1"
$pdf = curl.exe -fsS -F "file=@paper.pdf;type=application/pdf" "$api/documents" | ConvertFrom-Json
$body = @{question="What findings does this paper report?"; mode="quick"} | ConvertTo-Json
$item = Invoke-RestMethod -Method Post "$api/research/sessions" -ContentType application/json -Body $body
$run = "$api/research/sessions/$($item.id)"
$scope = @{source_types=@("pdf"); document_ids=@($pdf.id)} | ConvertTo-Json
Invoke-RestMethod -Method Post "$run/start" -ContentType application/json -Body $scope
curl.exe -N "$run/events/stream"
Invoke-RestMethod "$run/status"
(Invoke-RestMethod "$run/report").markdown
Invoke-RestMethod "$run/evidence"
```

A stream frame contains a UUID `id` and a JSON event in `data`. Reconnect with
`Last-Event-ID` to resume after that event. An unknown or foreign cursor returns
404. Terminal streams close after replay.
The stream uses `no-transform` to prevent compression from delaying live frames. Events contain operational summaries
only. Poll status for warnings and errors. Report label `[E1]` matches evidence
`citation="E1"`. Follow its `claim_id` and `source_id` to the corresponding rows.

Invalid selections return 422, missing documents 404, incompatible settings,
active deletion or invalid transitions 409 and exhausted run capacity 429.
Active or cited documents and sources cannot be removed. For cancelled or
failed runs inspect the timeline. Create a fresh session to retry.
