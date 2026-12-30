import hashlib
import math
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pymupdf
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from qdrant_client import QdrantClient, models
from sqlalchemy.orm import Session

from app.config import Settings
from app.main import create_app
from app.models import Source
from app.rag.chunks import clean, split_page
from app.rag.embeddings import BGEEncoder, IndexUnavailable, MockEncoder, normalize
from app.rag.index import VectorIndex

DOCS = "/api/v1/documents"
SEARCH = "/api/v1/retrieval/search"
SESSIONS = "/api/v1/research/sessions"


def pdf(*pages: str, encrypted=False, scanned=False) -> bytes:
    with pymupdf.open() as doc:
        doc.set_metadata({"title": "Test PDF", "author": "Fixture"})
        for text in pages:
            page = doc.new_page()
            page.insert_text((30, 50), text)
            if scanned:
                image = pymupdf.Pixmap(pymupdf.csRGB, (0, 0, 20, 20), False)
                image.clear_with(230)
                page.insert_image(pymupdf.Rect(20, 100, 220, 300), pixmap=image)
        if encrypted:
            return doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=uuid4().hex)
        return doc.tobytes()


def upload(client, data, name="../../test.pdf", mime="application/pdf"):
    return client.post(DOCS, files={"file": (name, data, mime)})


def test_documents_restart_and_selection(settings: Settings):
    data = pdf("Photosynthesis in plants", "Wind turbines offshore")
    with TestClient(create_app(settings)) as client:
        response = upload(client, data)
        assert response.status_code == 201, response.text
        row = response.json()
        assert row["sha256"] == hashlib.sha256(data).hexdigest()
        assert row["page_count"] == 2 and row["filename"] == "test.pdf"
        assert row["status"] == "ready" and row["details"]["author"] == "Fixture"
        assert "pages" not in row and "pdf" not in row
        duplicate = upload(client, data)
        assert duplicate.status_code == 200 and duplicate.json() == row
        assert client.get(DOCS).json() == [row]
        assert client.get(DOCS + "/" + row["id"]).json() == row
        index = client.app.state.index
        assert index._client.count(index.name).count == 2
        query = {"query": "wind turbines"}
        result = client.post(SEARCH, json=query).json()
        assert result["embedding_provider"] == "mock"
        item = result["evidence"][0]
        assert item["document_id"] == row["id"] and item["page_number"] == 2
        assert item["similarity"] > 0.8 and "Wind turbines" in item["text"]
    with TestClient(create_app(settings)) as api:
        assert api.post(SEARCH, json=query).json() == result
        assert api.post(SEARCH, json={**query, "min_similarity": 0.999}).json()[
            "insufficient_evidence"
        ]
        second = upload(api, pdf("Wind turbines")).json()
        selected = {**query, "document_ids": [row["id"]]}
        assert api.post(SEARCH, json=selected).json() == result
        assert api.post(SEARCH, json={**query, "source_types": ["web"]}).json()[
            "insufficient_evidence"
        ]
        session = api.post(SESSIONS, json={"question": "test"}).json()
        path = f"{SESSIONS}/{session['id']}/evidence"
        assert api.post(path, json=query).json()["insufficient_evidence"]
        scoped = api.post(path, json=selected).json()["evidence"][0]
        assert scoped["chunk_id"] == item["chunk_id"]
        assert scoped["session_id"] == session["id"]
        source_id = UUID(scoped["source_id"])
        with Session(api.app.state.engine) as db:
            assert db.get(Source, source_id).document_id == UUID(row["id"])
        assert api.post(path, json=query).json()["insufficient_evidence"]
        assert api.get(f"{SESSIONS}/{session['id']}").json()["status"] == "pending"
        assert api.delete(DOCS + "/" + row["id"]).status_code == 204
        with Session(api.app.state.engine) as db:
            assert db.get(Source, source_id) is None
        assert api.get(DOCS + "/" + row["id"]).status_code == 404
        assert api.post(SEARCH, json=selected).status_code == 404
        assert api.post(SEARCH, json=query).json()["evidence"][0]["document_id"] == second["id"]
        index = api.app.state.index
        assert index._client.count(index.name).count == 1


def test_invalid_files(client, settings):
    for content in (b"", b"not pdf", b"%PDF-1.1 corrupt", pdf("private", encrypted=True)):
        assert upload(client, content).status_code == 422
    assert upload(client, b"irrelevant", "thing.exe").status_code == 415
    assert upload(client, b"irrelevant", mime="text/plain").status_code == 415
    settings.max_pdf_mb = 1
    assert upload(client, b"x" * 1100000).status_code == 413
    settings.max_pdf_pages = 1
    assert upload(client, pdf("A", "B")).status_code == 422
    assert client.get(DOCS).json() == []


def test_blank_and_scanned(client):
    assert upload(client, pdf("")).json()["status"] == "empty"
    result = upload(client, pdf("", scanned=True)).json()
    assert result["status"] == "needs_ocr" and result["ocr_pages"] == [1]
    assert client.post(SEARCH, json={"query": "text"}).json()["insufficient_evidence"]


def test_parallel_uploads(client):
    data = pdf("concurrency")
    with ThreadPoolExecutor(2) as pool:
        codes = list(pool.map(lambda _: upload(client, data).status_code, range(2)))
    assert sorted(codes) == [200, 201]
    assert len(client.get(DOCS).json()) == 1


def test_chunks():
    encoder = MockEncoder()
    text = "one two three four five\n\nsix seven eight nine ten"
    owner = uuid4()
    chunks = list(split_page(text, owner, 3, encoder, 8, 2))
    assert chunks == list(split_page(text, owner, 3, encoder, 8, 2))
    assert chunks[0].original == "one two three four five"
    assert chunks[1].original.startswith("four five")
    assert chunks[-1].original.endswith("ten")
    assert all(c.page == 3 and len(encoder.offsets(c.text)) <= 6 for c in chunks)
    assert clean(" A+B\x00   \n x^2 ") == "A+B x^2"
    with pytest.raises(ValidationError):
        Settings(_env_file=None, chunk_size=10, chunk_overlap=8)


def test_embeddings(settings):
    encoder = MockEncoder()
    vectors = encoder.documents(["first", "second"])
    assert vectors[0] == encoder.query("first")
    assert len(vectors[0]) == 384 and math.isclose(math.hypot(*vectors[0]), 1.0)
    assert "model" not in BGEEncoder(settings).__dict__
    for invalid in ([1], [0] * 384, [float("nan")] * 384):
        with pytest.raises(IndexUnavailable):
            normalize(invalid)


def test_dimension_mismatch(settings):
    index = VectorIndex(settings)
    client = QdrantClient(path=str(settings.qdrant_path))
    try:
        client.create_collection(
            index.name, vectors_config=models.VectorParams(size=8, distance=models.Distance.COSINE)
        )
    finally:
        client.close()
    with pytest.raises(IndexUnavailable, match="Incompatible"):
        index.search("test", [uuid4()], ["pdf"], 1, 0)


def test_embedding_failure_rolls_back(client, monkeypatch):
    def fail(texts):
        raise IndexUnavailable("unavailable")

    monkeypatch.setattr(client.app.state.index.encoder, "documents", fail)
    result = upload(client, pdf("Test"))
    assert result.status_code == 503
    assert client.get(DOCS).json() == []


def test_batched_index_and_top_k(client, settings, monkeypatch):
    index = client.app.state.index
    settings.embedding_batch_size = 2
    lengths = []
    original = index.encoder.documents

    def encode(texts):
        lengths.append(len(texts))
        return original(texts)

    monkeypatch.setattr(index.encoder, "documents", encode)
    item = upload(client, pdf("solar", "solar cell", "solar", "solar collector array")).json()
    assert lengths == [2, 2]
    first = client.post(SEARCH, json={"query": "solar", "top_k": 1}).json()["evidence"]
    assert len(first) == 1 and first[0]["text"] == "solar"
    hits = client.post(SEARCH, json={"query": "solar", "top_k": 10}).json()["evidence"]
    assert len(hits) == 3 and hits[0] == first[0]
    assert lengths == [2, 2]
    assert client.delete(DOCS + "/" + item["id"]).status_code == 204
    assert index._client.count(index.name).count == 0


def test_offline_answer(client, settings, monkeypatch):
    from app.llm.base import ProviderError
    from app.llm.ollama import OllamaProvider

    calls = []

    async def generate(self, prompt):
        calls.append(prompt)
        if len(calls) > 1:
            raise ProviderError("network")
        return "Fixture answer"

    row = upload(client, pdf("Solar cell efficiency")).json()
    body = {"query": "Solar", "document_ids": [row["id"]]}
    path = "/api/v1/retrieval/offline"
    assert client.post(path, json=body).status_code == 409
    # Retain the mock encoder created at startup, intercept only the local LLM boundary.
    settings.offline_mode = True
    settings.llm_provider = "ollama"
    settings.embedding_provider = "bge"
    monkeypatch.setattr(OllamaProvider, "generate_text", generate)
    reply = client.post(path, json=body).json()
    assert reply["answer"] == "Fixture answer" and reply["evidence"][0]["page_number"] == 1
    assert "Solar cell efficiency" in calls[0]
    assert client.post(path, json=body).status_code == 503
