# Day 1 architecture

```mermaid
flowchart LR
    Browser -->|same origin| Next[Next.js 16 · port 3000]
    Next -->|/api/v1 rewrite| API[FastAPI · port 8000]
    API -->|request scoped session| ORM[SQLAlchemy]
    ORM --> DB[(SQLite)]
    Alembic -->|schema changes| DB
    Smoke[Provider smoke CLI] --> Factory[Provider selection]
    Factory -->|default| Mock[Deterministic fixture]
    Factory -->|explicit live opt-in| Live[OpenAI-compatible HTTP]
```

Next.js serves the workspace. SWR fetches real history and health. A successful
POST commits the session before returning its ID. The UI refreshes session lists
and navigates to `/sessions/{id}`. No job is scheduled. The provider boundary is
exercised independently of CRUD.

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
