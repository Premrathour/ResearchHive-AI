from uuid import UUID, uuid5

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Document, DocumentStatus, ResearchSession, Source
from app.rag.index import VectorIndex
from app.rag.schemas import Passage, RetrievalInput, RetrievalOutput, SourceView
from app.rag.search import Hit, Paper, public_url


def check_scope(
    db: Session, session_id: UUID | None, document_ids: list[UUID] | None = None
) -> None:
    if session_id and not db.get(ResearchSession, session_id):
        raise HTTPException(404, "Research session not found")
    if document_ids:
        present = set(db.scalars(select(Document.id).where(Document.id.in_(document_ids))))
        if present != set(document_ids):
            raise HTTPException(404, "Selected document not found")


def identities(row: Source) -> list[str]:
    return Hit(
        title=row.title,
        url=public_url(row.url),
        source_type=row.source_type,
        provider=row.provider,
        paper=Paper(**row.details),
    ).identities()


def save_sources(
    db: Session, index: VectorIndex, session_id: UUID, hits: list[Hit]
) -> list[SourceView]:
    """Preserve the first retrieved snapshot so evidence never changes underneath a citation."""
    with index.lock:
        check_scope(db, session_id)
        existing = db.scalars(
            select(Source).where(Source.session_id == session_id, Source.document_id.is_(None))
        )
        known = {key: row for row in existing for key in identities(row)}
        selected = {}
        for hit in hits:
            keys = hit.identities()
            if not keys:
                continue
            source = next((known[key] for key in keys if key in known), None)
            if source is None:
                source = Source(
                    id=uuid5(session_id, keys[0]),
                    session_id=session_id,
                    title=hit.title,
                    url=hit.url,
                    content=hit.excerpt,
                    source_type=hit.source_type,
                    provider=hit.provider,
                    score=hit.score,
                    details=hit.paper.model_dump() if hit.paper else {},
                )
                db.add(source)
            known.update(dict.fromkeys(keys, source))
            selected[source.id] = source
        db.commit()
        return [SourceView.model_validate(source) for source in selected.values()]


def link_passages(db: Session, session_id: UUID, passages: list[Passage]) -> None:
    """Give PDF hits a session-owned citation ID without copying the file or its vectors."""
    linked: set[UUID] = set()
    for passage in passages:
        if not passage.document_id:
            continue
        source_id = uuid5(session_id, "pdf:" + str(passage.document_id))
        if source_id not in linked and db.get(Source, source_id) is None:
            db.add(
                Source(
                    id=source_id,
                    session_id=session_id,
                    document_id=passage.document_id,
                    source_type="pdf",
                    provider="pymupdf",
                    title=passage.title,
                    details=passage.details,
                )
            )
        linked.add(source_id)
        passage.source_id = source_id
        passage.session_id = session_id
    if linked:
        db.commit()


def retrieve(
    db: Session,
    index: VectorIndex,
    params: RetrievalInput,
    session_id: UUID | None,
    hits: list[Hit] | None = None,
    providers: dict[str, str] | None = None,
    source_ids: list[UUID] | None = None,
) -> RetrievalOutput:
    settings = index.settings
    with index.lock:
        check_scope(db, session_id, params.document_ids)
        if session_id and hits:
            save_sources(db, index, session_id, hits)
        ids = []
        if session_id:
            sources = select(Source).where(
                Source.session_id == session_id,
                Source.source_type.in_(params.source_types),
                Source.content.is_not(None),
            )
            if source_ids is not None:
                sources = sources.where(Source.id.in_(source_ids))
            for source in db.scalars(sources):
                if source.content:
                    index.ensure(source)
                    ids.append(source.id)
        # Sessions never implicitly include the entire private library.
        if "pdf" in params.source_types and (params.document_ids or session_id is None):
            documents = select(Document).where(Document.status == DocumentStatus.ready)
            if params.document_ids is not None:
                documents = documents.where(Document.id.in_(params.document_ids))
            for doc in db.scalars(documents):
                index.ensure(doc)
                ids.append(doc.id)
        threshold = (
            params.min_similarity if params.min_similarity is not None else settings.min_similarity
        )
        evidence = index.search(
            params.query,
            ids,
            params.source_types,
            params.top_k or settings.retrieval_top_k,
            threshold,
        )
        if session_id:
            link_passages(db, session_id, evidence)
        return RetrievalOutput(
            evidence=evidence,
            insufficient_evidence=not evidence,
            embedding_provider=settings.embedding_provider,
            providers=providers or {},
        )
