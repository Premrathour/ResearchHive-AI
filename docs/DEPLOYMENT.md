# Local deployment and storage

## Recommended topology

```mermaid
flowchart TB
  subgraph Windows[Windows single-user host]
    Setup[Setup.bat] -->|locked dependencies and build| Files[Local installation]
    Start[Start.bat] -->|private process record| Owner[Workspace process]
    Stop[Stop.bat] -->|validated stop request| Owner
    Owner --> UI[Next.js 127.0.0.1 port 3000]
    Owner --> API[FastAPI 127.0.0.1 port 8000]
    Browser --> UI
    UI -->|API rewrite and SSE| API
    API -->|loopback port 11434| Ollama[Existing Ollama and Qwen]
    API --> SQL[(SQLite)]
    API --> CPU[Cached BGE on CPU] --> Index[(Local Qdrant)]
    Test[Test.bat] --> Results[Separate evaluation artifacts]
    UI -->|read summaries| Results
  end
```

Use [native setup](INSTALLATION.md). Production Next.js means an optimized
build. The app is a single-user MVP with no login. Keep loopback bindings,
no port forwarding, no tunnels and no public proxies. The web rewrite is
fixed at port 8000. Use 3000 for the UI. Ollama defaults to localhost:11434.
A nonstandard loopback daemon must already be running.

The Windows launcher checks PID, CIM creation time, executable name, script
path and a per-launch random token before requesting shutdown by file.
A private Windows job ties Next and its descendants to the Python service.
Uvicorn closes its lifespan on normal shutdown. A stale PID cannot authorize
a kill. Launcher state is local to the checkout. A user controlling that
folder can change the app. Finish runs before stopping. Interrupted sessions
can be marked failed on restart and must be retried explicitly.

## Backup and restore

| Default location | Contents and retention |
| --- | --- |
| `apps/api/researchhive.db` | SQLite sessions, raw PDFs, page text, reports, claims, links, events. Include any matching journal, WAL and SHM files |
| `apps/api/.data/qdrant/` | Entire local vector store with excerpts. Keep with its matching database |
| `ml/evaluation/results/` | Latest mock/local JSON and CSV and archived runs. Test menu archives previous local output |
| `.env` | Private settings. Keep separately protected |
| `.hive/` | Setup progress, server stdout/stderr and transient ownership files. Exclude launcher state from restores |
| User Hugging Face cache | Usually `%USERPROFILE%\.cache\huggingface\hub`. Keep the BGE model subfolder with blobs and snapshots for disconnected use |
| Ollama model store | Managed separately by Ollama, normally `%USERPROFILE%\.ollama\models` |
| Browser downloads | User-exported Markdown and printed PDFs. Back up separately |

1. Finish evaluation, use Stop and verify both app ports closed. Stop any
   manual servers using the data. Check overrides in the configuration.
2. Copy the database family, vector folder, evaluation outputs and private
   settings together into a dated, protected folder outside Git. Include
   exported reports if needed. Keep a note of the source commit. Never
   copy a live index or database. Check that the backup opens on a separate copy.
3. Restore into a **fresh** checkout of the matching version with all services
   stopped. Preserve the old installation intact. Restore to the same relative
   paths, adjust absolute paths and run Setup. Check History, a known citation
   and a PDF search. Keep the original backup until verified.
4. Cache and model folders may be reused in place. Preserve permissions and
   relative links when moving them. Never distribute user caches or credentials.

## Optional Docker target

Compose configuration is prepared. **Image builds and runtime are unverified.**
Native Windows is the supported target for validation. Docker is optional.
An image build downloads substantial CPU and web dependencies. No weights
or root environment file are copied into images. Build contexts use allowlists.

Both services use host networking and explicitly listen on 127.0.0.1. No
ports are published. This reduces network isolation between containers and
local services. Only use trusted images on a dedicated trusted machine.
[Docker host networking](https://docs.docker.com/engine/network/drivers/host/)
requires Linux Engine or opt-in Docker Desktop 4.34+ with Linux containers.
Desktop may require sign-in, does not support this mode with Enhanced
Container Isolation, and its layer-4 forwarding differs from Linux.
Windows loopback reachability has not been tested. Do not assume that
`host.docker.internal` can reach a loopback daemon. Never widen OLLAMA_HOST,
disable security controls or expose app ports to work around this.

For an already eligible host, stop native ResearchHive and leave Ollama
on loopback. Copy **only** the cached `models--BAAI--bge-small-en-v1.5`
directory under `.hive/docker-bge/`, preserving blobs, refs and snapshots.
Ensure the container user can read it. This binds a model-only cache read-only.
The Compose profile fixes offline Ollama and CPU BGE independently of native
settings. From the root, after reviewing the downloads and host mode, run

```powershell
docker compose config --quiet
docker compose build
docker compose run --rm --no-deps api python -m app.research.verify_local --check tags
docker compose run --rm --no-deps api python -m app.rag.smoke
docker compose up -d --wait
docker compose ps
```

If the probes fail, stop and use native Windows. Verify host listeners are
loopback-only and check the browser and proxied health endpoint. Health
checks cover transport and storage, with model checks separate. For shutdown
use `docker compose down`. Keep the named `data` volume mounted at `/data`
for SQLite and Qdrant across recreations. Never remove volumes during upgrade.
Back up that volume offline with the engine's volume export tool and restore
to a new volume before attaching a replacement instance. Host evaluation
results are mounted read-only. Native data is separate.

Docker Desktop is free for certain uses including personal use and
education. Check [current eligibility and commercial conditions](https://docs.docker.com/subscription/desktop-license/)
before using it in an organization. The native deployment needs no Docker
subscription, billing account or hosted service.
