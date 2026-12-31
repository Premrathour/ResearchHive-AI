# ResearchHive AI · résumé content

## One line

Built a local-first research application that traces generated claims to PDF pages and source excerpts.

## CV bullets

- Built a Next.js and FastAPI research workspace with eight LangGraph agents, parallel retrieval and replayable server-sent events.
- Implemented PDF retrieval with PyMuPDF, CPU BGE integration and local Qdrant, linking claim verdicts to session-scoped SQLite evidence and page citations.
- Developed a 24-case synthetic evaluation suite comparing direct generation, single-pass RAG and a multi-agent workflow, with automated checks for citation integrity and false support.

## Technical project description

ResearchHive AI is a local research workspace for exploring evidence behind a
generated report. I designed a typed FastAPI service, a Next.js dashboard
and a LangGraph workflow that plans questions, runs selected retrieval
branches in parallel and budgets follow-up research. SQLite preserves
sessions and source snapshots. Qdrant ranks document passages. A schema-based
Ollama integration targets Qwen 2.5 3B, with a CPU Sentence Transformers
embedding path. Python checks citation ownership and page references before
saving each report. React Flow displays live and replayed activity.

I also built a reproducible evaluation harness with synthetic PDFs, fixed
claim labels, baseline comparisons and stage timings. Linux automation
covered 120 backend and six frontend tests. Mock runs exposed missed
contradictions even when every citation resolved. Windows installation,
real inference through the application and model quality measurements are
pending.
