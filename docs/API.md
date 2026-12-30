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
