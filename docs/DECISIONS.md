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
- **Untrusted inputs.** React renders questions as text. All retrieved
  material must remain untrusted data and cannot authorize tool use.

## Day 2 decisions

- **One local database for files and provenance.** SQLite blobs avoid user-
  controlled paths. Size and signature checks precede parsing. A separate
  PyMuPDF process runs with isolated Python imports, a minimal environment,
  a 20-second timeout and a Linux memory limit. This reduces risk but is not
  an OS security sandbox. Scans require a future OCR stage.
- **Bounded provider access.** Direct HTTPX provider requests use fixed HTTPS
  destinations, no redirects, per-provider locks, bounded retries, a 5 MB
  response limit and Retry-After handling. arXiv requests are serialized with
  a 3.1-second gap. Results are interleaved by rank because provider relevance
  scores are on different scales. The API never fetches returned URLs.
- **Reproducible evidence.** Keep the first snapshot of each session source.
  Skip records without usable citation identity. Keep missing metadata empty.
  A match indicates relevance only. Claim verification belongs to Day 3.
- **CPU-first embeddings.** The optional PyTorch package uses the CPU index.
  BGE uses a query prefix, unprefixed passages and unit vectors. Separate
  mock and BGE collections prevent mixing incompatible vector spaces. Mock
  hashing is deterministic but cannot reliably match paraphrases.
- **Local vector storage.** A process-wide client per application lifespan and
  a reentrant lock serialize access across worker threads. This limits throughput.
  SQLite and Qdrant have no shared transaction. SQL determines eligibility,
  failed PDF indexing rolls back SQL, and the index is rebuilt on demand when
  missing. An abrupt crash can leave unused points. The local MVP does not
  include a background cleanup worker.
- **Ranking.** Cosine search, a threshold and exact normalized-text deduplication
  keep latency and dependencies low. A future evaluation must justify a reranker.

## Zero-cost policy for all phases

Ollama runs Qwen 2.5 locally with a small 3B default. Its JSON schema format
is validated again with Pydantic. The adapter retries transient errors only.
A missing model or malformed reply never activates a mock. Local execution
trades hosted fees for memory and CPU time. The RX 7600S needs on-device
verification. BGE stays on CPU.

DDGS 9.16.3 uses its synchronous text API in a worker thread with a fixed
DuckDuckGo backend, bounded timeouts, serialized calls, two-second spacing,
a 120-second block cooldown and a five-minute in-memory cache of up to 128
queries. Unofficial access can fail. Do not bypass blocks or usage terms.
Crossref and arXiv require no key. Retain successful results when one fails.
Only optional free endpoints are permitted. Do not enable paid fallback,
hosted telemetry or mandatory account integrations. Follow PyMuPDF AGPL
terms for free use and review licensing before distribution.

## Day 3 decisions

- **Deterministic control, bounded inference.** LangGraph handles conditional
  fan-out, joins and loops. The local model handles planning, extraction and
  semantic checks. Python owns tool permissions, budgets, IDs and Markdown.
  This saves model calls and makes stopping rules testable.
- **Passage IDs over whole documents.** A small prompt contains only the
  question or claim and a few ranked excerpts. Byte budgeting avoids another
  tokenizer download but can discard useful context, especially for long
  non-English inputs. The 180/600 second targets are configurable limits.
- **Verification has two layers.** Foreign keys and explicit citation checks
  establish provenance. Entailment is a model judgment. A cited statement can
  still be false. Preserve both sides of disputes and omit unresolved claims
  from factual conclusions. Literal mock checks measure wiring only.
- **One worker with replay.** A conditional status update prevents duplicate
  launches. SQLite stores milestones and allows SSE reconnection without a
  broker. Recovery marks orphaned runs failed. This trades automatic resumption
  and horizontal scaling for a small local deployment.
- **Local by construction.** Only planned terms reach selected network tools.
  External LLM adapters cannot execute the graph. The LangGraph dependency
  includes the LangSmith client, but tracing is disabled for each run. No
  LangSmith account, server or key is used.

## Day 5 decisions

- **Separate quality from wiring.** Use fixed page labels, a labelled claim
  check and a deterministic link audit. A valid reference can still support
  a wrong or irrelevant answer. Preserve exact predictions for human review.
- **Comparable local workloads.** Keep one Qwen slot, 4,096 context tokens,
  a 512-token output limit and small evidence batches. Measure extra graph
  calls instead of hiding their cost. Test three cases before all 24.
- **Cache only completed index IDs.** Qdrant marker counts repeated on every
  search. Cache up to 1,024 immutable IDs under the existing lock. Invalidate
  on deletion, close or capacity. No document text or model replies are
  cached here. Cross-process updates remain unsupported.
- **Defend the browser boundary.** CORS alone does not prevent simple writes.
  Restrict browser origins to loopback and reject foreign writes before parsing.
  Explicitly bound standalone offline prompts in UTF-8 bytes, including JSON
  escapes, the output allowance and template reserve.
- **Local artifact dashboard.** Keep summaries separate from case traces.
  Read fixed files on the Next.js server. Avoid a new database, analytics
  account, hosted inference dependency or browser-side file access.

## Day 6 decisions

- Native Windows keeps the existing Ollama daemon on loopback, avoids image
  downloads and permits offline starts after initial setup. Optional Docker
  uses host networking only on compatible, verified hosts.
- Setup creates private offline BGE defaults only for new installations.
  Bare Python settings retain the lightweight development defaults. Start
  shows active providers and fails on unavailable required models.
- The launchers validate a per-run identity and signal a private supervisor.
  Windows job ownership covers child processes without killing by image name.
  Ollama is independent. The trade-off is one managed workspace per checkout.
- Keep the base CI environment free of weights. An updated CPU lock addresses
  upstream advisories. Actual BGE and Windows checks remain release gates.
- A candidate is a review point. Publishing stable requires observed local
  results, license review and separate owner approval.
