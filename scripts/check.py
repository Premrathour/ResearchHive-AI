"""Run from the repository root with uv run --project apps/api --locked python scripts/check.py."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "apps" / "api"
WEB = ROOT / "apps" / "web"


def main() -> None:
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise SystemExit("Install Node.js with npm first.")
    with TemporaryDirectory() as directory:
        database = Path(directory) / "check.db"
        env = dict(
            os.environ,
            DATABASE_URL=f"sqlite:///{database}",
            LLM_PROVIDER="mock",
            EMBEDDING_PROVIDER="mock",
            WEB_PROVIDER="mock",
            ACADEMIC_PROVIDER="mock",
            QDRANT_PATH=str(Path(directory) / "vectors"),
        )
        for args in [
            ["ruff", "check", ".", "../../scripts", "../../ml/evaluation"],
            ["ruff", "format", "--check", ".", "../../scripts", "../../ml/evaluation"],
            ["alembic", "upgrade", "head"],
            ["alembic", "check"],
            ["pytest", "-q"],
            ["app.llm.smoke"],
        ]:
            subprocess.run([sys.executable, "-m", *args], cwd=API, env=env, check=True)
    for name in ("lint", "typecheck", "test", "build"):
        subprocess.run([npm, "run", name], cwd=WEB, check=True)


if __name__ == "__main__":
    main()
