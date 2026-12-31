from collections.abc import Iterator
from datetime import UTC
from itertools import islice
from threading import RLock
from uuid import UUID

from qdrant_client import QdrantClient
from qdrant_client import models as qm

from app.config import Settings
from app.models import Document, Source
from app.profiling import timed
from app.rag.chunks import Chunk, clean, split_page
from app.rag.embeddings import DIMENSION, BGEEncoder, Encoder, IndexUnavailable, MockEncoder
from app.rag.schemas import Passage


def match(key: str, value: str) -> qm.FieldCondition:
    return qm.FieldCondition(key=key, match=qm.MatchValue(value=value))


class VectorIndex:
    """One lazily opened local client per lifespan, protected across FastAPI worker threads."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.lock = RLock()
        self.encoder: Encoder = (
            BGEEncoder(settings) if settings.embedding_provider == "bge" else MockEncoder()
        )
        self.name = (
            f"rh_v1_{settings.embedding_provider}_{settings.chunk_size}_{settings.chunk_overlap}"
        )
        self._client: QdrantClient | None = None
        # SQL snapshots are immutable. Cache only IDs with a complete marker in this client.
        self._indexed: set[UUID] = set()

    def _open(self) -> QdrantClient:
        if self._client is None:
            try:
                client = QdrantClient(
                    path=str(self.settings.qdrant_path), force_disable_check_same_thread=True
                )
            except (RuntimeError, OSError):
                raise IndexUnavailable("Use one API process per Qdrant storage directory") from None
            try:
                if not client.collection_exists(self.name):
                    client.create_collection(
                        self.name,
                        vectors_config=qm.VectorParams(size=DIMENSION, distance=qm.Distance.COSINE),
                    )
                params = client.get_collection(self.name).config.params.vectors
                if (
                    not isinstance(params, qm.VectorParams)
                    or params.size != DIMENSION
                    or params.distance != qm.Distance.COSINE
                ):
                    raise IndexUnavailable("Incompatible Qdrant vector size or metric")
            except Exception:
                client.close()
                raise
            self._client = client
        return self._client

    def close(self) -> None:
        with self.lock:
            self._indexed.clear()
            if self._client:
                self._client.close()
                self._client = None

    def delete(self, key: str, identifier: UUID) -> None:
        with self.lock:
            self._indexed.clear()
            if not self._client and not self.settings.qdrant_path.exists():
                return
            client = self._open()
            for collection in client.get_collections().collections:
                if collection.name.startswith("rh_v1_"):
                    client.delete(
                        collection.name,
                        points_selector=qm.FilterSelector(
                            filter=qm.Filter(must=[match(key, str(identifier))])
                        ),
                    )

    def _chunks(self, item: Source | Document) -> Iterator[Chunk]:
        pages = (
            enumerate(item.pages, 1) if isinstance(item, Document) else [(None, item.content or "")]
        )
        for page, text in pages:
            yield from split_page(
                text,
                item.id,
                page,
                self.encoder,
                self.settings.chunk_size,
                self.settings.chunk_overlap,
            )

    def ensure(self, item: Source | Document) -> None:
        """SQL owns immutable snapshots. A final point marks complete, replayable batches."""
        with self.lock:
            client = self._open()
            if item.id in self._indexed:
                return
            if len(self._indexed) >= 1024:
                self._indexed.clear()
            complete = qm.Filter(
                must=[
                    match("source_id", str(item.id)),
                    qm.FieldCondition(key="complete", match=qm.MatchValue(value=True)),
                ]
            )
            if client.count(self.name, count_filter=complete).count:
                self._indexed.add(item.id)
                return
            pdf = isinstance(item, Document)
            metadata = {
                "source_id": str(item.id),
                "source_type": "pdf" if pdf else item.source_type,
                "document_id": str(item.id) if pdf else None,
                "session_id": None if pdf else str(item.session_id),
                "provider": "pymupdf" if pdf else item.provider,
                "url": None if pdf else item.url,
                "title": item.title,
                "details": item.details,
                "retrieved_at": item.created_at.replace(tzinfo=UTC).isoformat(),
            }
            chunks = list(islice(self._chunks(item), 2049))
            if len(chunks) > 2048:
                raise IndexUnavailable(
                    "Chunk budget exceeded. Split the document or reduce overlap."
                )
            size = self.settings.embedding_batch_size
            for offset in range(0, len(chunks), size):
                batch = chunks[offset : offset + size]
                with timed("document_embedding"):
                    vectors = self.encoder.documents([c.text for c in batch])
                points = [
                    qm.PointStruct(
                        id=str(c.id),
                        vector=vector,
                        payload={
                            **metadata,
                            "page_number": c.page,
                            "chunk_index": c.index,
                            "chunk_id": str(c.id),
                            "text": c.original,
                            "complete": c is chunks[-1],
                        },
                    )
                    for c, vector in zip(batch, vectors, strict=True)
                ]
                client.upsert(self.name, points=points, wait=True)
            if chunks:
                self._indexed.add(item.id)

    def search(
        self, query: str, ids: list[UUID], kinds: list[str], limit: int, threshold: float
    ) -> list[Passage]:
        if not ids:
            return []
        with self.lock:
            try:
                with timed("query_embedding"):
                    vector = self.encoder.query(query)
            except ValueError:
                from fastapi import HTTPException

                raise HTTPException(422, "Query exceeds tokenizer limit") from None
            filters = qm.Filter(
                must=[
                    qm.FieldCondition(
                        key="source_id", match=qm.MatchAny(any=[str(id_) for id_ in ids])
                    ),
                    qm.FieldCondition(key="source_type", match=qm.MatchAny(any=kinds)),
                ]
            )
            with timed("vector_search"):
                result = self._open().query_points(
                    self.name,
                    query=vector,
                    query_filter=filters,
                    score_threshold=threshold,
                    limit=limit * 4,
                    with_payload=True,
                )
            seen = set()
            evidence = []
            for point in sorted(result.points, key=lambda p: (-p.score, str(p.id))):
                payload = point.payload or {}
                text = clean(payload["text"]).casefold()
                if text in seen or point.score < threshold:
                    continue
                evidence.append(
                    Passage(**payload, similarity=round(min(1.0, max(-1.0, point.score)), 6))
                )
                seen.add(text)
                if len(evidence) >= limit:
                    break
            return evidence
