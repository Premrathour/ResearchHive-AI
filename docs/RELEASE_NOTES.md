# ResearchHive AI v1.0.0-rc.1 — Local research with inspectable evidence

**Proposed source candidate. Real Windows inference validation is pending.**
This is an engineering portfolio MVP for one trusted user. No public deployment
or production readiness claim is included.

## Highlights

- Plan a question, choose local PDFs or optional online sources, and watch
  selected branches execute through a replayable event stream.
- Review supported claims, opposing evidence, limitations and exact page
  excerpts. Save a Markdown copy or print to PDF.
- Use local Ollama with qwen2.5:3b, CPU BGE, SQLite and Qdrant. No paid APIs
  or hosted orchestration are required.
- Compare retrieval methods, verifier decisions and graph outputs on 24
  project-authored synthetic cases. Review limitations before reporting scores.

## Install or upgrade

Target Windows x64 with PowerShell 5.1, Git, Python 3.11, uv, Node 24 LTS
and the installed Ollama model. Extract the source ZIP. Double-click
Setup.bat, then Start.bat. Test.bat runs selected checks. Stop.bat leaves
Ollama and research data intact. See [installation](INSTALLATION.md).
No models, dependencies or private data are bundled.

For earlier checkouts, stop all services, [back up](DEPLOYMENT.md#backup-and-restore),
save user changes, review the new offline and BGE defaults and run Setup.
The Day 5 schema stays at 0004. Restore the earlier checkout and matching
cold backup if an upgrade fails. Do not downgrade a live database.

## Verification and limitations

Linux regression checks passed 120 Python and six Node tests, production
build, browser checks, migrations and mock smoke. Docker configuration and
Dockerfile checks passed. Container execution and native Windows lifecycle
remain unverified. Qwen quality and trained BGE performance have no recorded
results. The mock verifier missed every contradiction in the repeated fixture
experiment. See [evaluation](EVALUATION.md).

No authentication, OCR or distributed workers. Internet providers can throttle
or fail. Check all citations manually. Review [third-party obligations](../THIRD_PARTY_NOTICES.md).
Stable publication requires [local validation and explicit approval](RELEASE_CHECKLIST.md).
