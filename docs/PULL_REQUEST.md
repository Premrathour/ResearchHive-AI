# Prepare the local-first ResearchHive AI release candidate

## Summary

Package the completed research workflow for a single Windows user. Add setup,
managed start and stop, a verification menu with archived outputs, and an
optional loopback-only Docker configuration. Tighten context validation,
refresh CPU security pins and move the workflow actions to Node 24.
Include setup, privacy, release, evaluation and portfolio documentation.

## Review focus

- Existing .env and persistent storage are preserved. New installs prefer
  offline documents and CPU BGE. No model is pulled at startup.
- The Windows supervisor scopes shutdown to one recorded instance. The
  daemon remains independent. Check ownership handling on the target laptop.
- No schema changes or new hosted services. Review the optional host network
  constraints, third-party licensing and real-inference release gates.

## Evidence

Linux checks passed 120 Pytest cases, 6 Node tests, Ruff, migration/schema
comparison, ESLint, TypeScript and a production build. Chromium covered PDF
research with mock providers, SSE replay, error handling and citations.
The three-case mock smoke completed 19 measurements with zero errors or skips.
Dockerfile and Compose static checks passed. Real Windows setup, updated
CPU dependencies, Qwen/BGE evaluation and container runtime remain open.

## Rollback

Stop the app. Use the previous checkout and its matching cold backup. No
destructive reset, automatic merge, default-branch change or publication
is included.
