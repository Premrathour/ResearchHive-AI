# Presenting ResearchHive AI

## 30-second pitch

ResearchHive AI helps me check where a research answer came from. I can
upload a paper, ask a question, follow eight specialized agents and open
the exact passage behind a claim. I built the workflow with LangGraph,
FastAPI and Next.js, with local model support through Ollama. I also wrote
an evaluation suite because a working citation can still lead to a wrong
conclusion. Laptop validation is the next step.

## Two-minute recruiter explanation

Imagine you have several technical papers and need to explain a design
decision. A summary saves reading time, but when someone asks which page
supports a particular conclusion, you need a way back to the original text.

I built ResearchHive AI around that moment. A user chooses the documents
and asks a question. A planner breaks it down. Searches can run in parallel,
and the workflow compares passages before writing a report. If evidence
is missing, it can try again within a limit. The user can watch progress,
cancel a run and reopen the result later.

My main engineering decision was to separate what a model can suggest from
what the application can verify. The model can propose a finding. My code
checks whether every reference belongs to the selected material. The user
can inspect the quote and decide whether it supports the statement.

I targeted a student laptop. The design uses a local Ollama model, CPU
embeddings and files on disk. It needs no hosted AI subscription. Online
search is optional.

To check my assumptions I built a small evaluation corpus and compared
three ways of answering the same questions. The deterministic mock workflow
produced valid references while missing important disagreements. That
showed me why citation integrity and answer quality deserve different
tests. The software checks passed on Linux. Real Windows inference and
performance measurements are still pending.

## Four-minute technical demonstration

Prepare a non-sensitive two-page PDF with a distinctive sentence on page 2.
Keep the labelled [mock gallery](../assets/README.md) available. Use it if the
local models are unverified or a run would exceed the presentation time.
State which mode is visible before showing any output.

| Time | Show and say |
| --- | --- |
| 0:00–0:30 | Open Overview. “A report can look convincing and still misrepresent a source. I want to check one specific claim.” Point out persisted sessions and the provider label. |
| 0:30–1:05 | Open Knowledge Base. Upload the PDF and search for a distinctive phrase. Compare the retrieved page to the file. Explain page-aware chunks and cosine ranking. Mock mode hashes words. The real path uses cached CPU BGE. |
| 1:05–1:45 | Choose New Research, Quick, offline documents and the PDF. Ask a question about page 2. Start once. “FastAPI saves a pending session and a separate start schedules the graph. The planner can only use my selected tools.” |
| 1:45–2:20 | Open Workflow. Show skipped web and academic branches, activity events and the join. Explain parallelism when online sources are selected. “Ollama is the intended local inference service. Schema validation and a one-call slot constrain the 3B model.” If needed switch explicitly to a saved demonstration. |
| 2:20–3:10 | Open a report and select E1. Compare the source, page, quote and verdict. Ask whether the excerpt really answers the question. Show gaps or conflicts where present. Show Markdown and print export. Reopen from History. |
| 3:10–3:45 | Open Evaluation. Explain the direct, single RAG and graph comparison. Point to the mock label. “144 links resolved, but our literal verifier missed every contradiction. The link audit cannot establish factual correctness.” |
| 3:45–4:00 | Close with local storage, no required billing account and the remaining Windows validation. Mention that public hosting needs an entirely different security boundary. |
