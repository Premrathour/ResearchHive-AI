from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Claim, Evidence, Report, ResearchSession, ResearchTask, Source, Stance


def test_foreign_keys_and_cascade(client: TestClient):
    with Session(client.app.state.engine) as db:
        db.add(ResearchTask(session_id=uuid4(), description="orphan"))
        with pytest.raises(IntegrityError, match="FOREIGN KEY"):
            db.commit()
        db.rollback()
        a, b = ResearchSession(question="A"), ResearchSession(question="B")
        a.claims.append(Claim(text="test"))
        a.sources.append(Source(title="first"))
        a.report = Report(markdown="test")
        b.sources.append(Source(title="second"))
        db.add_all([a, b])
        db.commit()

        def link(source: Source) -> Evidence:
            return Evidence(
                session_id=a.id,
                claim_id=a.claims[0].id,
                source_id=source.id,
                quote="test",
                stance=Stance.supports,
            )

        db.add(link(b.sources[0]))
        with pytest.raises(IntegrityError, match="FOREIGN KEY"):
            db.commit()
        db.rollback()
        db.add(link(a.sources[0]))
        db.commit()
        assert db.scalar(select(Evidence)) is not None
        session_id = a.id
    response = client.delete(f"/api/v1/research/sessions/{session_id}")
    assert response.status_code == 204
    with Session(client.app.state.engine) as db:
        for model in [Evidence, Claim, Report]:
            assert db.scalar(select(model)) is None
        assert db.scalars(select(Source.title)).all() == ["second"]


def test_day_one_migration_preserves_existing_citations(tmp_path):
    import sqlite3

    from alembic import command
    from alembic.config import Config

    from app.config import API_DIR

    path = tmp_path / "legacy.db"
    config = Config(str(API_DIR / "alembic.ini"))
    config.attributes["database_url"] = f"sqlite:///{path}"
    command.upgrade(config, "0001")
    connection = sqlite3.connect(path)
    session_id, source, claim = [uuid4().hex for _ in range(3)]
    with connection:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute(
            """INSERT INTO research_sessions
            VALUES ('Original question','deep','pending',?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
            (session_id,),
        )
        connection.execute(
            """INSERT INTO sources
            VALUES ('Source',NULL,'Text',?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
            (session_id, source),
        )
        connection.execute(
            """INSERT INTO claims
            VALUES ('Claim','unverified',?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
            (session_id, claim),
        )
        connection.execute(
            """INSERT INTO evidence
            VALUES (?,?,?,'Quote',NULL,'supports',?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""",
            (session_id, claim, source, uuid4().hex),
        )
    command.upgrade(config, "head")
    assert connection.execute("SELECT quote FROM evidence").fetchall() == [("Quote",)]
    assert connection.execute("SELECT provider FROM sources").fetchall() == [("legacy",)]
    assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()
