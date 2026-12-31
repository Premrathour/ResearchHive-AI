# ResearchHive AI · interview questions

## Architecture and orchestration

1. **What does the user gain over a plain chat window?** A report retains the exact quotes, source snapshots, verification decisions and execution history. A reader can challenge a specific statement without rerunning the model.
2. **Why LangGraph?** Its StateGraph expresses conditional branch selection, a join and bounded loops explicitly. I can test routing separately from prompt quality. It runs in process without a hosted coordinator.
3. **Which agents actually exist?** Supervisor, planner, web, academic, document, analysis, verification and report. Aggregation is a deterministic join. Several nodes use ordinary Python, so eight agents do not imply eight model instances.
4. **Who controls tool access?** The start request specifies allowed source types and ready PDF IDs. Python validates and schedules them. Generated text cannot authorize another tool.
5. **How does state survive parallel writes?** Reducers merge per-branch maps and deduplicate warnings. Passages live in a run-local pool. State carries references. The join assigns citation labels after the branches converge.
6. **How is parallelism bounded?** Selected branches share a graph superstep. They can overlap network waits. CPU work moves to a thread, vector operations use a lock, and model calls share one semaphore slot by default.
7. **What prevents infinite research?** Quick allows one extra round, Deep two. Follow-ups use pre-retrieval objectives and fixed terms. A repeat without new evidence stops. Deadlines and a recursion bound add safeguards.
8. **Why separate create from start?** Saving a question creates a pending row. Explicit start conditionally transitions it to running. Retrying a failed start can reuse the ID, and merely opening a page never spends inference time.
9. **What happens on cancellation or a crash?** The runner cancels the task and records terminal events. A native operation can finish in its thread. Startup marks orphaned runs failed. There is no durable mid-graph resume.

## Retrieval and storage

10. **Why store PDF bytes in SQLite?** It keeps documents, hashes and page text together without trusting uploaded filenames as paths. It makes backups larger, so upload and page limits matter.
11. **How do you handle scans?** PyMuPDF extracts selectable text page by page. Image-only pages are flagged for OCR. Mixed files can still contribute their text pages. The app does not perform OCR.
12. **Why overlap chunks?** Surrounding context can preserve a sentence split by a boundary. The 512-token target reserves special tokens, uses 64 tokens of overlap by default and never crosses a page. More overlap increases storage and repeated matches.
13. **How do embeddings differ from keyword search?** BGE maps passages and prefixed questions to 384-dimensional normalized vectors. Lexical overlap scores shared terms. The fixture encoder hashes words and can collide. Semantic performance still requires a real test.
14. **Why Qdrant local mode?** It gives persistent cosine search and payload filters without a server. One lifespan client and a lock simplify ownership at the cost of concurrent throughput.
15. **Can a query leak evidence from another session?** SQLite resolves eligible sources and selected documents before vector search. Filtering, session IDs and composite foreign keys constrain links. This is provenance enforcement within a single-user app. Multi-tenant isolation is absent.
16. **What if indexing is interrupted?** Stable IDs allow repeat upserts. A completion marker records successful indexing. SQLite controls visibility. Separate stores lack a shared transaction, so crashes can leave unused points.
17. **How are duplicates handled?** Hashes identify repeated PDFs. Canonical URLs, DOIs and titles help identify duplicate online records. Normalized passage text is deduplicated after ranking. Similar paraphrases may survive.
18. **Why use a similarity threshold?** It permits an empty result when the best match is weak. Lowering it trades more recall for more distractors. Cosine similarity is not a calibrated confidence score.

## Inference and evidence

19. **How is Ollama integrated?** A loopback HTTP adapter sends non-streaming generation requests with a model, options and optional JSON schema. It validates responses and normalizes timeouts, missing models and malformed output. It cannot silently switch to mocks.
20. **Why a 3B model?** It fits the intended laptop more readily than a larger model. Smaller models can struggle with instruction following and contradiction detection. The trade-off needs matched measurements.
21. **What is quantization here?** Quantization uses fewer bits to represent weights, reducing memory at a possible quality cost. Inspect the actual Ollama model metadata. The reported 2.2 GB loaded size alone cannot identify the quantization scheme.
22. **What proves GPU offload?** The owner observed 100% GPU in Ollama on the RX 7600S. Inspect `ollama ps` during a backend run to verify that path. This observation does not measure throughput. Embeddings stay on CPU.
23. **How do you handle 4,096 tokens?** Default settings reserve 512 output tokens and 256 for template overhead. The graph conservatively bounds serialized UTF-8 bytes, shrinks excerpts and limits batch size. Byte counting can underuse the context.
24. **Why validate schema-constrained generation twice?** Ollama constrains decoding. Pydantic validates types locally. Domain checks then reject out-of-batch IDs. A valid object can still express a wrong judgment.
25. **How do prompts resist injection?** Instructions define the task and label input fields as untrusted. Python owns tool selection, network queries and citation issuance. These controls limit side effects. Malicious text can still bias model judgments.
26. **How is a conflict resolved?** The verifier returns supporting and contradicting passage IDs. Direct conflict takes precedence. Support without conflict yields a supported claim. Neither yields insufficient evidence. Both sides can appear in the conflict section.
27. **What makes a citation structurally valid?** The reference must match its claim, stance, selected chunk and session-owned source. Inline and reference labels must agree. The evaluation additionally checks the PDF page and exact quote.
28. **Why deterministic Markdown?** Rendering verified records in Python prevents the model from inventing reference labels during formatting. It makes report structure testable, at the cost of less flexible prose.

## Full stack and operations

29. **Why FastAPI?** It supports typed Pydantic inputs, validation, OpenAPI and asynchronous streaming. Sync storage calls still need short transactions so they do not monopolize the event loop.
30. **Why SSE over WebSockets?** Progress is one-way. The browser sends commands through ordinary HTTP and uses EventSource for replay and updates. Event UUIDs and Last-Event-ID support reconnection.
31. **How does the browser avoid duplicate timelines?** It keeps a set of received UUIDs, closes streams on terminal state or unmount and polls status during active runs. Browser tests replayed extra frames against 22 saved events.
32. **What is Next.js responsible for?** The App Router serves the dashboard. A same-origin rewrite forwards the API, React Flow displays actual execution events and a dynamic server page reads fixed evaluation summaries.
33. **Why restrict CORS if the app runs locally?** A hostile web page may attempt browser writes to localhost. The API checks write origins before parsing. Local tools can still access the API, so loopback and trusted device access remain essential.
34. **How do you stop only the intended process?** The Windows launcher validates PID, creation time, script path, process name and random token. A stop file signals the supervisor. A Windows job owns its descendants. On-device testing is pending.
35. **What deployment trade-off did you make?** Native Windows avoids a separate Docker network and reuses the installed daemon. Optional host networking requires explicit compatibility checks. Opening Ollama to the LAN would violate the design.

## Testing and measurement

36. **Which tests exercise real components?** Linux tests use actual SQLite, Alembic, local Qdrant, PDF parsing and LangGraph. HTTP providers and model behavior are controlled. Chromium separately exercises the built UI, exports and SSE.
37. **How do you measure ranking?** Recall@K measures the fraction of relevant pages retrieved. Precision@K divides relevant hits by K. MRR rewards early first hits. Two no-page questions are excluded from ranking averages and retained for answer evaluation.
38. **Why macro F1 and false support?** Macro F1 weights each verdict equally. False support counts unsafe endorsements. The fixture missed all contradictions, which overall accuracy alone obscured.
39. **Is the multi-agent design better than direct generation?** The experiment compares question-only, single retrieval plus generation and the full graph on identical questions. The graph has extra calls and conflict fields. No real advantage is established.
40. **How can every reference resolve while every graph answer fails exact match?** The fixture copies real sentences, including irrelevant extras. Every link may be valid while the predicted finding set differs from the gold set. Paraphrases also challenge exact scoring.
41. **What optimization did you test?** Caching completed index IDs reduced repeated marker queries. Observed warm fixture medians were 6.50 and 4.29 ms for 47 samples each. That isolated observation says nothing about Qwen speed.
42. **What would you improve first?** Validate the laptop and inspect false support and near-match cases. Expand adjudicated examples before trying hybrid ranking or a larger model. Measure the same held-out questions and record resource costs.
