# ResearchHive architecture

```mermaid
flowchart LR
    Browser -->|same origin| Next[Next.js 16 · port 3000]
    Next -->|/api/v1 rewrite| API[FastAPI · port 8000]
    API -->|request scoped session| ORM[SQLAlchemy]
    ORM --> DB[(SQLite)]
    Alembic -->|schema changes| DB
    API -->|explicit start| Graph[LangGraph and eight agents]
    Graph --> Tools[Selected retrieval services]
    Tools --> Vector[(Local Qdrant)]
    Tools --> ORM
    Graph --> Factory[Provider selection]
    Graph --> Report[Validated Markdown and evidence]
    Report --> ORM
    Smoke[Provider smoke CLI] --> Factory
    Factory -->|default| Local[Ollama on loopback]
    Factory -->|tests| Mock[Deterministic fixture]
    Smoke -->|optional outside graph| Live[OpenAI-compatible HTTP]
```

Next.js serves the landing page and workspace. The API persists a pending
session on creation. Only an explicit start request schedules a graph run.

FastAPI creates one engine per application lifespan. Each request gets a
short-lived synchronous SQLAlchemy session. Sync routes run in FastAPI's thread
pool. Request logs contain the route template, ID, HTTP method, timestamp,
status and duration. Unexpected failures add the exception class. The request
body, credentials and SQL parameters are excluded.

## Storage

```mermaid
erDiagram
    RESEARCH_SESSIONS ||--o{ RESEARCH_TASKS : plans
    RESEARCH_SESSIONS ||--o{ SOURCES : collects
    RESEARCH_SESSIONS ||--o{ CLAIMS : contains
    RESEARCH_SESSIONS ||--o| REPORTS : produces
    RESEARCH_SESSIONS ||--o{ AGENT_EVENTS : records
    CLAIMS ||--o{ EVIDENCE : evaluates
    SOURCES ||--o{ EVIDENCE : supplies
    DOCUMENTS |o--o{ SOURCES : linked_by
```

Every row has a UUID primary key and creation and update timestamps. SQLite
stores UTC without timezone information. API responses use ISO 8601 with `Z`.
Revision `0001` defines these additional fields.

| Table | Fields and constraints |
| --- | --- |
| research_sessions | question, mode, status. Indexes on status and (created_at, id) |
| research_tasks | session_id, description, indexed status |
| sources | session_id, title, optional URL and content |
| claims | session_id, text, verdict (unverified, supported, contradicted, disputed) |
| evidence | session_id, indexed claim_id and source_id, quote, optional locator, stance (supports or contradicts) |
| reports | unique session_id, markdown |
| agent_events | session_id, agent, event_type, message. Timeline index on (session_id, created_at, id) |

Direct session foreign keys are indexed. Composite keys on evidence reference
`(session_id, id)` on both claims and sources to prevent cross-session citations.
Every connection enables `PRAGMA foreign_keys=ON`. Deleting a session cascades
through its data. Source and claim deletion also cascades to linked evidence.
Migration `0004` adds cancelled to pending, running, completed and failed.
New sessions always start pending.

## Day 2 retrieval

```mermaid
flowchart TD
    Upload[Bounded multipart PDF] --> Hash[SHA-256 deduplication]
    Hash --> Parse[PyMuPDF subprocess]
    Parse --> SQL[(SQLite documents and sources)]
    Query[Normalized question] --> Scope[Session and document selection]
    Scope -->|Optional online research| Search[DDGS / Crossref / arXiv or optional providers]
    Search --> Dedupe[Canonical URL, DOI and title matching]
    Dedupe --> SQL
    SQL --> Split[Page and paragraph aware chunks]
    Split --> Encoder[CPU BGE or mock hashing]
    Encoder --> Vectors[(Local Qdrant · 384 dimensions)]
    Scope --> QueryVector[Query embedding]
    QueryVector --> Rank[Scoped cosine search]
    Vectors --> Rank
    Rank --> Evidence[Threshold, deduplication and provenance]
    Evidence -->|Explicit graph or offline answer| Generation[Bounded local generation]
```

- Revision `0002` adds source type, provider, score and JSON metadata.
  Sources are immutable session snapshots. Their creation timestamp records
  initial retrieval. The document table stores unique SHA-256 hashes, filenames,
  sizes, metadata, processing status, OCR page numbers, original bytes and
  extracted page strings. Listing queries defer bytes and page text.
- Revision `0003` adds indexed `sources.document_id`. The first matching PDF
  passage in a session creates a source reference. The same file can serve
  several sessions without duplicating vectors. Deleting a session leaves the
  global library intact. Active and cited PDFs are protected. Deleting an unused PDF removes its references.
- PDF IDs derive from the file hash. Online source IDs derive from session and
  canonical identity. Chunk UUIDs derive from owner, page, index and original text.
  Offsets come from the active tokenizer. The 512-token default reserves special
  tokens, targets 64 tokens of overlap and never crosses a page. Cleaned text is
  re-tokenized before embedding. The original passage stays in the payload.
- Qdrant uses one collection per encoder and chunk configuration. A final
  point marks successful indexing. Stable upserts allow batch replay. SQLite
  determines eligible IDs before each vector query. The API filters by those
  IDs and source type, considers up to four times top-k candidates, then
  deduplicates normalized passages and orders ties by point ID.
- Standalone retrieval returns candidate evidence only. Graph execution is explicit.

## Zero-cost operating modes

- Offline PDF question → explicit document IDs → local SQLite and Qdrant →
  CPU BGE → top passages → loopback Ollama → answer with original evidence.
  Ollama HTTP requests ignore environment proxies and redirects. No tools
  are available to the model. Treat output as unverified.
- Online discovery → keyless DDGS or parallel arXiv and Crossref → existing
  normalization, indexing and ranking. Provider errors remain visible.
  OpenAlex and Tavily require explicit selection and free access.
- All phases must run without cloud accounts or credits. Local LangGraph runs
  disable tracing even when global developer settings enable it.

## Day 3 execution

```mermaid
flowchart TD
    Start[Explicit start] --> S[Supervisor]
    S -->|First pass| P[Planner]
    P --> F{Selected branches}
    F -->|web| W[Web]
    F -->|academic| A[Academic]
    F -->|pdf| D[Document intelligence]
    W --> J[Aggregate and rank]
    A --> J
    D --> J
    J -->|New round adds nothing| S
    J --> N[Analysis]
    N --> V[Verification]
    V --> S
    S -->|Gap and budget remaining| F
    S -->|Done| R[Report generation]
    R --> E[(SQLite)]
    E -->|SSE replay| UI[Session page]
```

- **Supervisor and planner.** The supervisor coordinates a local LangGraph
  StateGraph. The planner proposes typed objectives, source preferences and
  queries. Python restricts scheduling to selected tools and selected ready
  PDFs. No model can invoke a tool. Follow-ups use an initial objective matched
  to the gap and fixed search terms. Neither excerpts nor model-generated gap
  text enter internet queries. Empty repeat rounds stop.
- **Retrieval.** Network branches call Day 2 providers concurrently. The PDF
  branch uses local retrieval in a worker thread. Qdrant operations share the
  existing lock. A graph superstep joins all enabled branches. The join
  interleaves search ranks, preserves immutable SQL snapshots, reruns scoped
  cosine ranking and deduplicates text. Only pointers cross graph channels.
  Per-run caches hold passages. Explicit reducers merge branch maps by key
  and deduplicate warnings. One join assigns stable session citation labels.
- **Analysis and verification.** The model extracts short claims in groups
  of up to three passages. The verifier checks each claim against the selected
  batches, starting with its proposed IDs. Unknown IDs cannot support a claim.
  Direct conflict takes precedence over support. Otherwise absent support
  yields `insufficient_evidence`. The model can misjudge relevance or conflict.
- **Report.** Python renders Markdown with supported findings, separate
  conflicts, gaps and references. Validation checks source ownership, selected
  chunk IDs, stance and report labels. One transaction saves claims, evidence,
  the report and completion events. The browser renders text, fixed headings
  and citation anchors. It never interprets raw report HTML.

### Limits and recovery

- Qwen uses a 4,096-token context. Reserve 256 for template overhead and 512
  for output by default. Conservatively bound the serialized prompt by UTF-8
  bytes, clip question and passage prefixes, and shrink excerpts until they
  fit. Schemas constrain Ollama via its format field. One repair is allowed for
  invalid or truncated JSON. Provider retries, graph recursion, round count,
  maximum concurrent runs and wall time are bounded. Model calls share one
  semaphore slot by default. No hosted tracing is needed.
- A conditional SQLite update claims a pending session. One asyncio task
  owns each running graph. The only terminal states are completed, cancelled
  and failed. Completed runs carry a partial flag for gaps, conflict, missing
  support, failures or a deadline. Timeout saves completed checks. Cancellation
  stops scheduling and records a terminal event. A worker already executing
  native vector code may finish its current operation.
- Migration `0004` adds session timing and execution metadata, the new verdict,
  chunk, page and citation columns. SQLite parent tables are rebuilt inside a
  migration-only transaction with a foreign key check before commit. Application
  connections enforce keys. Interrupted runs become failed on restart. There
  is no durable in-flight checkpoint. Use one process and retry in a new session.

## Day 4 dashboard

```mermaid
sequenceDiagram
    actor User
    participant UI as Next.js workspace
    participant API as FastAPI
    participant Graph as Background LangGraph run
    participant DB as SQLite
    User->>UI: Choose sources and start
    UI->>API: POST sessions
    API-->>UI: Pending UUID
    UI->>API: POST start with selected tools and PDF IDs
    API->>Graph: Schedule one task
    API-->>UI: Accepted
    UI->>API: GET status and open SSE
    loop Until terminal event
        Graph->>DB: Persist agent events and task results
        API->>DB: Read new events
        API-->>UI: Replay and stream event UUIDs
        UI->>UI: Update React Flow and timeline
    end
    Note over Graph,DB: Successful completion commits report, claims and evidence with final events
    UI->>API: Read report, sources, claims and evidence
    User->>UI: Select citation
    UI->>UI: Resolve label to source, passage and claims
```

- The shell uses same-origin requests and SWR for connectivity and persisted
  rows. Overview and History fetch 100 sessions per page and deduplicate by
  ID before counting, sorting or filtering. This favors simple, accurate
  local counts over scalability. Large histories will need server-side totals.
- A submission lock spans creation and start. A failed start retains the
  pending ID. A reload reads status without launching work. Status refreshes
  every four seconds while active. EventSource retries with Last-Event-ID.
  A closed connection can replay from the start. A set of UUIDs removes
  duplicates. Terminal events and unmount close the stream.
- React Flow shows eight agents plus a deterministic merge step. Unselected
  branches are skipped. A follow-up resets eligible retrieval and downstream
  stages. The Architecture page shows an idle graph with no event feed.
- The viewer parses the backend's heading, bullet and citation conventions
  into React text nodes. Only known evidence labels open dialogs. External
  URLs require HTTP(S) and no embedded credentials. Downloads preserve the
  saved Markdown. Print CSS isolates the report for browser PDF export.
- Upload progress measures sent bytes. Indexing has a separate processing
  state. The optional loopback Ollama probe checks model presence without
  inference. It never returns credentials, storage paths or server addresses.

## Day 5 measurement path

```mermaid
flowchart LR
    Data[Fixed pages and cases] --> PDFs[Generated PDFs]
    PDFs --> Index[Temporary SQLite and Qdrant]
    Index --> Rank[Keyword and vector comparison]
    Index --> Single[Single RAG]
    Index --> Graph[Production LangGraph workflow]
    Data --> Check[Fixed claim and evidence pairs]
    Check --> Verify[Verification Agent]
    Data --> Direct[Question only]
    Rank & Single & Graph & Verify & Direct --> Score[Independent deterministic scoring]
    Score --> Results[Local JSON and CSV]
    Results -->|Summary only| Dashboard[Next.js evaluation page]
```

The CLI owns a separate engine and one locked index for the whole experiment.
It uses the application parser, index, graph, ledger and verification code.
Separate API and browser tests exercise transport, lifecycle and SSE. A
context-local collector records timings, counts and available Ollama token
usage only during evaluation. Worker threads inherit the context via
`asyncio.to_thread`. Timings can nest or overlap across concurrent branches.
The two fixed summary paths under `ml/evaluation/results` are read on demand
by the Next.js server. Opening the dashboard never launches inference.
See [evaluation](EVALUATION.md) for scoring and interpretation.

## Release topology

See the [Windows deployment diagram](DEPLOYMENT.md#recommended-topology) for process ownership, persistent paths and optional container boundaries.
