"""Run with uv run --locked --extra bge python -m app.research.verify_local."""

import argparse
import asyncio
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import pymupdf
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.config import API_DIR, Settings
from app.llm import OllamaProvider, get_provider
from app.llm.base import ProviderError
from app.llm.smoke import Greeting
from app.main import create_app
from app.research.report import validate_citations

FACT = "The Orchard test station uses solar panels to power its irrigation pump."
QUESTION = "What powers the irrigation pump at the Orchard test station?"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit("FAIL — " + message)


async def inference(settings: Settings, *, tags_only: bool = False) -> None:
    provider = get_provider(settings)
    require(isinstance(provider, OllamaProvider), "Select LLM_PROVIDER=ollama")
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=5) as client:
            r = await client.get(str(settings.ollama_base_url).rstrip("/") + "/api/tags")
            r.raise_for_status()
            names = {m["name"] for m in r.json()["models"]}
        require(settings.llm_model in names, "Configured model is absent from ollama list")
        print("Ollama available ·", settings.llm_model)
        if tags_only:
            return
        text = await provider.generate_text("Respond briefly with a greeting.")
        require(bool(text.strip()), "Empty text response")
        print("Backend text generation passed.")
        result = await provider.generate_json('Return {"message":"hello"} as JSON.', Greeting)
        require(result.provider == "ollama" and bool(result.output.message.strip()), "Invalid JSON")
        print("Backend schema validation passed.")
    except (httpx.HTTPError, KeyError, ValueError, ProviderError) as exc:
        raise SystemExit(
            f"FAIL — Check loopback Ollama and ollama list ({type(exc).__name__})."
        ) from None


def verify_report(client: TestClient, seconds: float) -> None:
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((40, 70), FACT)
        data = pdf.tobytes()
    api = "/api/v1"
    upload = client.post(
        api + "/documents", files={"file": ("orchard.pdf", data, "application/pdf")}
    )
    require(
        upload.status_code == 201, "PDF indexing failed. Check cached CPU BGE. " + upload.text[:250]
    )
    sid = client.post(api + "/research/sessions", json={"question": QUESTION}).json()["id"]
    path = api + "/research/sessions/" + sid
    doc_id = upload.json()["id"]
    payload = {"source_types": ["pdf"], "document_ids": [doc_id]}
    started = time.perf_counter()
    require(client.post(path + "/start", json=payload).status_code == 202, "Start rejected")
    while True:
        run = client.get(path + "/status").json()
        if run["status"] != "running":
            break
        require(time.perf_counter() - started < seconds + 15, "Workflow polling timed out")
        time.sleep(0.4)
    print(f"Offline workflow elapsed {time.perf_counter() - started:.2f} s")
    require(run["status"] == "completed", str(run["execution"].get("error", "Run failed")))
    response = client.get(path + "/report")
    require(response.status_code == 200, "Report missing")
    md = response.json()["markdown"]
    print(md)
    claims = client.get(path + "/claims").json()
    sources = client.get(path + "/sources").json()
    mappings = client.get(path + "/evidence").json()
    require(bool(mappings) and not run["partial"], "Expected a complete report with citations")
    docs = {s["id"] for s in sources if s["document_id"] == doc_id and s["session_id"] == sid}
    verified = {c["id"] for c in claims if c["verdict"] == "supported"}
    for m in mappings:
        require(
            m["source_id"] in docs
            and m["page_number"] == 1
            and bool(m["chunk_id"])
            and m["claim_id"] in verified
            and m["stance"] == "supports"
            and m["quote"].strip() == FACT,
            "Invalid citation provenance",
        )
    validate_citations(md, {int(m["citation"][1:]) for m in mappings})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", choices=["tags", "generation", "pdf"], default="pdf")
    check = parser.parse_args().check
    if check != "pdf":
        asyncio.run(
            inference(Settings(offline_mode=True, llm_provider="ollama"), tags_only=check == "tags")
        )
        return
    os.environ["HF_HUB_OFFLINE"] = "1"
    started = time.perf_counter()
    with TemporaryDirectory() as root:
        settings = Settings(
            offline_mode=True,
            llm_provider="ollama",
            embedding_provider="bge",
            database_url=f"sqlite:///{Path(root) / 'test.db'}",
            qdrant_path=Path(root) / "vectors",
            log_level="WARNING",
        )
        asyncio.run(inference(settings))
        cfg = Config(str(API_DIR / "alembic.ini"))
        cfg.attributes["database_url"] = settings.database_url
        command.upgrade(cfg, "head")
        with TestClient(create_app(settings)) as client:
            verify_report(client, settings.quick_budget.seconds)
    print("PASS — report and citation integrity. Review the claim wording above.")
    print(f"Total elapsed {time.perf_counter() - started:.2f} s")


if __name__ == "__main__":
    main()
