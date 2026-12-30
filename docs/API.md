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
Events are stored records. Streaming is deferred.

POST requires `question`, trimmed to 1–2000 characters without NUL. Optional
`mode` is `quick` (default) or `deep`. PATCH takes at least one of these
fields. Nulls, unknown fields and client-supplied status are rejected.
A session response includes `id`, `question`, `mode`, `status`, `created_at`
and `updated_at`. An event includes `id`, `session_id`, `agent`, `event_type`,
`message` and both timestamps.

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
| GET `/retrieval/config` | Active embedding provider and PDF size limit |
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
