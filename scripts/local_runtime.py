"""Windows launcher support. Never accept a shell command or destination from a PID file."""

import argparse
import asyncio
import ctypes
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "apps/api"
WEB = ROOT / "apps/web"
sys.path.insert(0, str(API))


def configure() -> None:
    from sqlalchemy.engine import make_url

    from app.config import Settings

    try:
        cfg = Settings()
    except Exception:
        raise SystemExit("Invalid configuration. Compare root .env with .env.example.") from None
    if cfg.llm_provider not in ("mock", "ollama"):
        raise SystemExit("The launcher supports LLM_PROVIDER=ollama or explicit mock only.")
    database = make_url(cfg.database_url).database
    if not database or database == ":memory:":
        raise SystemExit("Set DATABASE_URL to a persistent SQLite file.")
    Path(database).parent.mkdir(exist_ok=True, parents=True)
    cfg.qdrant_path.mkdir(exist_ok=True, parents=True)
    print(
        json.dumps(
            {
                "llm": cfg.llm_provider,
                "model": cfg.llm_model if cfg.llm_provider == "ollama" else "mock",
                "origin": str(cfg.ollama_base_url).rstrip("/"),
                "encoder": cfg.embedding_provider,
                "offline": cfg.offline_mode,
            }
        )
    )


def windows_job() -> None:
    """Keep an unnamed kill-on-close job for this process and its descendants only."""
    from ctypes import wintypes as w

    size = ctypes.c_size_t

    class Basic(ctypes.Structure):
        _fields_ = [
            ("times", ctypes.c_longlong * 2),
            ("flags", w.DWORD),
            ("min_working_set", size),
            ("max_working_set", size),
            ("active_limit", w.DWORD),
            ("affinity", size),
            ("priority", w.DWORD),
            ("scheduling", w.DWORD),
        ]

    class Extended(ctypes.Structure):
        _fields_ = [
            ("basic", Basic),
            ("io_counters", ctypes.c_ulonglong * 6),
            ("memory", size * 4),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateJobObjectW
    create.argtypes, create.restype = [w.LPVOID, w.LPCWSTR], w.HANDLE
    assign = kernel.AssignProcessToJobObject
    assign.argtypes, assign.restype = [w.HANDLE, w.HANDLE], w.BOOL
    configure_job = kernel.SetInformationJobObject
    configure_job.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
    configure_job.restype = w.BOOL
    limits = Extended()
    limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    handle = create(None, None)  # Non-inheritable. Windows closes it when this process exits.
    if (
        not handle
        or not configure_job(handle, 9, ctypes.byref(limits), ctypes.sizeof(limits))
        or not assign(handle, w.HANDLE(-1))  # GetCurrentProcess pseudo-handle
    ):
        raise ctypes.WinError(ctypes.get_last_error())


async def serve(token: UUID, dev: bool) -> None:
    import uvicorn

    node = shutil.which("node")
    if not node:
        raise SystemExit("Node.js is missing.")
    signal = ROOT / ".hive" / f"{token.hex}.stop"
    if os.name == "nt":
        windows_job()
    server = uvicorn.Server(
        uvicorn.Config(
            "app.main:app",
            host="127.0.0.1",
            port=8000,
            access_log=False,
            timeout_graceful_shutdown=8,
        )
    )
    command = [
        node,
        str(WEB / "node_modules/next/dist/bin/next"),
        "dev" if dev else "start",
        "--hostname",
        "127.0.0.1",
        "--port",
        "3000",
    ]
    with subprocess.Popen(command, cwd=WEB) as web:

        async def watch() -> None:
            while not signal.exists() and web.poll() is None:
                await asyncio.sleep(0.4)
            server.should_exit = True

        watcher = asyncio.create_task(watch())
        try:
            await server.serve()
        finally:
            watcher.cancel()
            if web.poll() is None:
                web.terminate()
                try:
                    web.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    web.kill()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", type=UUID)
    parser.add_argument("--dev", action="store_true")
    args = parser.parse_args()
    if args.serve:
        asyncio.run(serve(args.serve, args.dev))
    else:
        configure()
