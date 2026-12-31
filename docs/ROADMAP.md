# Beyond the candidate

| Priority | Work and decision criterion |
| --- | --- |
| Release gate | Validate Windows setup, lifecycle, real PDF inference and smoke metrics. Resolve licensing and any critical failures before considering stable publication |
| Evaluation quality | Add independently reviewed longer documents, paraphrases, multi-hop evidence and ambiguous conflicts. Track false support alongside recall and citation integrity |
| Retrieval experiments | Compare lexical, BGE and hybrid retrieval on the same split. Consider reranking only if recall and latency measurements justify it |
| Model trade-offs | With explicit download approval, compare larger local models on the same hardware. Measure context use, memory, timeouts and contradiction recall |
| Document coverage | Evaluate OCR, tables and additional permitted research providers. Retain source and page provenance |
| Shared use | Design authentication, authorization, isolated data stores, sandboxed parsing, quotas and security testing before any collaboration or public deployment |

These are proposals. The current release remains local and single-user.
