# Third-party software and model review

No project license has been assigned. The author must choose one before
granting reuse rights. A repository license cannot waive third-party
licenses, content rights, trademarks or service terms. This inventory is a
release review, not a substitute for the full upstream notices.

| Component | Terms and release implications |
| --- | --- |
| [PyMuPDF / MuPDF](https://pymupdf.readthedocs.io/en/latest/about.html#license) | AGPL or commercial licensing. The free path requires compliance with applicable AGPL obligations. Review the combined application, corresponding source, notices and network use. A subprocess alone does not resolve licensing |
| [Qwen2.5 3B Instruct](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/main/LICENSE) | Qwen Research terms. Check the installed tag with `ollama show qwen2.5:3b --license` and review use and redistribution restrictions, particularly commercial use. Do not assume the optional 7B license applies |
| [BGE small English v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) | MIT per upstream model card. Verify revision and retain license if redistributed. No weights are shipped |
| Ollama, FastAPI, SQLAlchemy, Alembic, Pydantic, LangGraph | MIT projects. Hosted services are separate and unnecessary |
| Sentence Transformers, Qdrant client | Apache-2.0. CPU PyTorch has BSD-style terms and bundled third-party notices |
| Next.js, React, React Flow, SWR, Radix, Tailwind CSS, shadcn/ui | MIT. Retain upstream copyright and permission notices for copied or redistributed code. Keep React Flow attribution |
| Fontsource Inter and Source Serif 4 | SIL OFL 1.1. Preserve font notices when distributing compiled UI assets |
| Lucide, Simple Icons | ISC with MIT Feather portions, and CC0 respectively. Respect brand and trademark rights |
| DDGS, arXiv, Crossref and optional providers | Library licensing does not grant unrestricted access to providers or reuse of indexed material. Follow applicable terms and rate limits |
| Docker | [Desktop eligibility](https://docs.docker.com/subscription/desktop-license/) varies by use. Review image licenses separately |

The source candidate excludes dependencies, compiled output, weights and
private data. Its screenshots show the existing UI with synthetic examples.
The legacy unreferenced `apps/web/public/valley.webp` has unconfirmed origin.
It is excluded from Git archives and Docker builds. Resolve rights before
redistributing the full checkout or serving that asset. Verify model terms
on the actual host. The cloud could not retrieve Hugging Face license files.

**Recommendation for review.** Evaluate AGPL-3.0-or-later for original code
if retaining the free PyMuPDF integration, subject to compatibility and rights
review. If a permissive distribution is essential, review replacement PDF
parsers or separate licensing first. No license change is applied here.
Before distributing binaries, collect exact notices from the resolved
`apps/api/uv.lock`, `apps/web/package-lock.json`, installed packages and
base images, include required license texts and provide corresponding source
where required. Do not package the models with the release.
