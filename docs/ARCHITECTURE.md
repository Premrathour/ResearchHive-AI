# ResearchHive architecture

```mermaid
flowchart LR
    Browser -->|same origin| Next[Next.js 16 · port 3000]
    Next -->|/api/v1 rewrite| API[FastAPI · port 8000]
    API -->|request scoped session| ORM[SQLAlchemy]
    ORM --> DB[(SQLite)]
    Alembic -->|schema changes| DB
    Smoke[Provider smoke CLI] --> Factory[Provider selection]
    Factory -->|default| Local[Ollama on loopback]
    Factory -->|tests| Mock[Deterministic fixture]
    Factory -->|explicit live opt-in| Live[OpenAI-compatible HTTP]
```

Next.js serves the workspace. SWR fetches real history and health. A successful
POST commits the session before returning its ID. The UI refreshes session lists
and navigates to `/sessions/{id}`. No job is scheduled. Only explicit inference actions invoke a language model.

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
Session and task status values are pending, running, completed or failed.
Only pending sessions are created in Day 1.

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
```

- Revision `0002` adds source type, provider, score and JSON metadata.
  Sources are immutable session snapshots. Their creation timestamp records
  initial retrieval. The document table stores unique SHA-256 hashes, filenames,
  sizes, metadata, processing status, OCR page numbers, original bytes and
  extracted page strings. Listing queries defer bytes and page text.
- Revision `0003` adds indexed `sources.document_id`. The first matching PDF
  passage in a session creates a source reference. The same file can serve
  several sessions without duplicating vectors. Deleting a session leaves the
  global library intact. Deleting a PDF removes all its references and evidence.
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
- Retrieval returns candidate evidence only. No LangGraph runs, claims,
  verdicts or agent events are generated.

## Zero-cost operating modes

- Offline PDF question → explicit document IDs → local SQLite and Qdrant →
  CPU BGE → top passages → loopback Ollama → answer with original evidence.
  Ollama HTTP requests ignore environment proxies and redirects. No tools
  are available to the model. Treat output as unverified.
- Online discovery → keyless DDGS or parallel arXiv and Crossref → existing
  normalization, indexing and ranking. Provider errors remain visible.
  OpenAlex and Tavily require explicit selection and free access.
- All phases must run without cloud accounts or credits. Future orchestration
  will use local LangGraph without hosted LangSmith tracing.
