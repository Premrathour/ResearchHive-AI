# Day 1 decisions

- **SQLite and Alembic.** A file persists across restarts without a service.
  Alembic owns schema creation, so a fresh checkout and upgrades follow the
  same path. SQLite serializes writers. Revisit contention before scaling.
- **Evidence within a session.** Composite foreign keys enforce provenance
  even for writes outside the API. A quote and locator can later identify
  the passage supporting or contradicting a claim.
- **Pending until orchestration exists.** The UI saves intent only. Neither
  submitting a question nor checking connectivity consumes model tokens.
  The server owns status. Stored events can later support streaming and replay.
- **Typed provider contract.** `generate_json(prompt, schema)` accepts a Pydantic
  model and validates JSON locally. JSON mode alone cannot guarantee field
  correctness or factual accuracy. The mock checks a fixed fixture against the
  same schema. Metadata identifies provider and model, with usage only when supplied.
- **Bounded live calls.** Each attempt has a wall-clock timeout (default 15 s).
  The adapter retries timeouts, transport errors, HTTP 408, 429 and 5xx with
  exponential delays starting at 250 ms. Two retries by default, four maximum.
  Default output cap is 512 tokens. Retried calls may incur additional costs.
  Authentication, rejected requests and malformed output fail without retry.
- **Same-origin UI.** Next.js forwards API requests to loopback. No provider
  key reaches browser code. CORS is an origin policy and offers no authentication.
  Run this single-user prototype locally only.
- **Untrusted inputs.** React renders questions as text. Future retrieved
  material must remain untrusted data and cannot authorize tool use. No
  retrieval or evaluation dependencies are installed yet.
