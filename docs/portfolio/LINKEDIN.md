# LinkedIn announcement draft

I built ResearchHive AI for a question I kept coming back to while reading technical reports. When a generated answer cites a source, how easily can I check what the source actually said?

In ResearchHive, clicking a citation opens the passage, page and associated claim. I can follow the research plan, see which sources were selected and revisit a saved run.

I used LangGraph for the workflow, FastAPI and SQLite for the API and research history, and Next.js with React Flow for the live workspace. The local path integrates Ollama, Qwen 2.5 3B, CPU embeddings and Qdrant. After setup, document research is designed to run without a hosted model or API key.

The most useful lesson came from testing. In my synthetic mock experiment, all 144 graph references resolved, yet the literal verifier missed every contradiction. That gave me two separate questions to measure — can I trace a claim, and does the evidence actually support it?

Linux regression tests and the mock evaluation are complete. Windows installation and real Qwen and BGE evaluation on my laptop are next. I’ll report those separately.

Project repository — https://github.com/Premrathour/ResearchHive-AI

#MachineLearning #SoftwareEngineering #RAG #LangGraph
