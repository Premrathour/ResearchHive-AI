# Windows installation · release candidate

**Target** Windows x64, normal user, one local checkout. Windows runtime
validation is pending. Use this guide after Day 6. No registration or billing
is needed for the native app. No CUDA or Docker required.

## Before setup

Download the reviewed source ZIP and extract it completely to a short,
writable folder such as `C:\Projects\ResearchHive AI`. Spaces are supported
by the launchers. Avoid network drives, synced folders and Program Files.
Alternatively, once the release branch is published, clone it explicitly.

```powershell
git clone --branch feature/day-06-release-preparation --single-branch https://github.com/Premrathour/ResearchHive-AI.git
cd ResearchHive-AI
```

Open the folder containing Setup.bat. Windows may hide file extensions.
Inspect downloaded scripts and verify the archive checksum against the
reviewed handoff. Use only trusted source files.

| Required tool | Check or official installation if missing |
| --- | --- |
| Windows PowerShell 5.1 | Included with supported Windows versions |
| [Git](https://git-scm.com/download/win) | Git for Windows on PATH |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Current stable, tested CLI 0.13.9 |
| [Python 3.11 x64](https://www.python.org/downloads/windows/) | A uv-managed 3.11 also works |
| [Node.js](https://nodejs.org/en/download) | 24 LTS recommended, minimum 22.13 with npm |
| [Ollama](https://ollama.com/download/windows) | Keep the installed daemon and existing qwen2.5:3b |

Only if prerequisites are absent, these are optional commands for a new
Windows machine. Run only the missing lines and reopen the terminal after
PATH changes. Skip Ollama installation on the target laptop.

```powershell
winget install --exact --id Git.Git
winget install --exact --id astral-sh.uv
winget install --exact --id OpenJS.NodeJS.LTS
winget install --exact --id Ollama.Ollama
uv python install 3.11
```

The target laptop already has Qwen. No launcher pulls or replaces it.
Keep Ollama's local-only settings and loopback listener. Check that
`ollama list` includes the configured tag if the launcher reports it missing.

## Double-click workflow

1. **Setup.bat** with the app stopped. Have internet for the first dependency
   install and several GiB free on both the project and cache drives. Setup
   warns below 5 GiB on the project drive. It checks prerequisites and ports,
   copies `.env.example` only when `.env` is absent, syncs the locked CPU
   environment and checks Ollama tags. If needed it starts a local daemon.
2. Setup checks BGE locally. If missing, it offers a one-time download of
   JSON configuration, vocabulary and safetensors from Hugging Face
   (roughly 130 MB). Answering **N** pauses setup. Check the error first
   if weights were already cached. No model download occurs without consent.
3. Setup installs locked web packages, builds Next.js, migrates SQLite and
   compares the schema. Wait for **Setup complete**. Reruns preserve settings
   and data. A valid installation with unchanged lockfiles skips npm ci.
   See `.hive\setup.log` for step history. Back up before upgrading.
4. **Start.bat** checks readiness, configured model, embeddings and migrations.
   It opens [ResearchHive](http://127.0.0.1:3000) after both services and the
   proxy respond. The [API docs](http://127.0.0.1:8000/docs) are local.
   Keep one API worker. After setup, PDF-only work can run disconnected.
5. **Stop.bat** after work finishes. It requests shutdown of this checkout's
   managed workspace. It leaves Ollama alone. Wait for the summary before
   backup or reinstall. Stop separately started developer servers with Ctrl+C.
6. **Test.bat** opens [the verification menu](EVALUATION.md#windows). Run
   benchmark workloads with the workspace stopped for comparable timings.
   Leave Ollama running. No benchmark runs automatically.

The batch wrappers use Windows PowerShell with no profile and a process-only
execution policy. They never change persistent policy or request elevation.
Do not bypass organization restrictions. Success returns 0, errors return
nonzero. Double-click windows pause so messages remain readable.

## Existing installation

Stop both services, make a [cold backup](DEPLOYMENT.md#backup-and-restore),
and review differences in `.env.example`. Existing process variables take
precedence over the root file. Earlier installs may specify mock embeddings
or allow internet search. Choose `EMBEDDING_PROVIDER=bge`,
`LLM_PROVIDER=ollama` and `OFFLINE_MODE=true` for the private release profile.
Rerun Setup after source updates and Start after configuration changes.
Keep separate Qdrant paths for different databases. The release uses schema 0004.

## Development

From the root, `Start.bat -Dev` uses Next development mode.
`Start.bat -NoBrowser` suppresses automatic opening. Both use the same
ownership tracking. For manual development after setup use two separate
terminals, with the launchers stopped.

```powershell
cd apps\api
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

```powershell
npm.cmd --prefix apps/web run dev
```

For a model-free developer demo, explicitly set LLM_PROVIDER, EMBEDDING_PROVIDER,
WEB_PROVIDER and ACADEMIC_PROVIDER to `mock` before manual startup. Use the
base locked environment for tests. The mock encoder hashes words, and the
mock graph copies excerpts. No Qwen quality can be inferred.
