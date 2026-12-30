from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import Settings
from app.main import create_app
from app.models import AgentEvent

ROOT = "/api/v1"
SESSIONS = ROOT + "/research/sessions"


def test_health_and_config(client: TestClient):
    response = client.get(ROOT + "/health", headers={"Origin": "http://localhost:3000"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert UUID(response.headers["x-request-id"])
    config = client.get(ROOT + "/config", headers={"Origin": "https://untrusted.example"})
    assert "access-control-allow-origin" not in config.headers
    assert config.json() == {
        "provider": "mock",
        "model": "deterministic",
        "modes": ["quick", "deep"],
    }
    assert SESSIONS in client.get("/openapi.json").json()["paths"]


def test_unmigrated_db():
    with TestClient(create_app(Settings(_env_file=None, database_url="sqlite:///:memory:"))) as api:
        response = api.get(ROOT + "/health")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "unavailable"


def test_crud(client: TestClient):
    assert client.get(SESSIONS).json() == []
    created = client.post(SESSIONS, json={"question": "  First? "})
    assert created.status_code == 201
    row = created.json()
    assert (row["question"], row["mode"], row["status"]) == ("First?", "quick", "pending")
    assert row["created_at"].endswith("Z")
    path = SESSIONS + "/" + row["id"]
    assert client.get(path).json() == row
    assert client.get(path + "/events").json() == []
    updated = client.patch(path, json={"question": "Second?", "mode": "deep"})
    assert updated.status_code == 200
    assert updated.json()["mode"] == "deep"
    assert updated.json()["question"] == "Second?"
    assert updated.json()["updated_at"] > row["updated_at"]
    assert client.get(SESSIONS).json() == [updated.json()]
    assert client.patch(path, json={"mode": "quick"}).json()["question"] == "Second?"
    assert client.delete(path).status_code == 204
    assert client.get(SESSIONS).json() == []
    for method, url, body in [
        ("GET", path, None),
        ("PATCH", path, {"mode": "deep"}),
        ("DELETE", path, None),
        ("GET", path + "/events", None),
    ]:
        response = client.request(method, url, json=body)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"


def test_pagination_and_events(client: TestClient):
    a, b = [client.post(SESSIONS, json={"question": name}).json() for name in ("one", "two")]
    assert client.get(SESSIONS + "?limit=1").json() == [b]
    assert client.get(SESSIONS + "?limit=1&offset=1").json() == [a]
    with Session(client.app.state.engine) as db:
        db.add(AgentEvent(session_id=UUID(a["id"]), event_type="test", agent="test", message="ok"))
        db.commit()
    assert client.get(f"{SESSIONS}/{a['id']}/events").json()[0]["message"] == "ok"
    assert client.get(f"{SESSIONS}/{b['id']}/events").json() == []


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"question": "   "},
        {"question": "\x00invalid"},
        {"question": "x" * 2001},
        {"question": 123},
        {"question": "Q", "mode": "fast"},
        {"question": "Q", "status": "completed"},
    ],
)
def test_invalid_creation(client: TestClient, body: dict):
    response = client.post(SESSIONS, json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert client.get(SESSIONS).json() == []


def test_invalid_update_and_query(client: TestClient):
    row = client.post(SESSIONS, json={"question": "Q"}).json()
    path = SESSIONS + "/" + row["id"]
    for payload in [{}, {"mode": None}, {"question": " "}, {"status": "running"}]:
        assert client.patch(path, json=payload).status_code == 422
    assert client.get(path).json() == row
    for suffix in ["/bad-id", "?offset=-1", "?limit=101"]:
        assert client.get(SESSIONS + suffix).status_code == 422


def test_persistence(settings: Settings):
    with TestClient(create_app(settings)) as api:
        row = api.post(SESSIONS, json={"question": "Persistent?", "mode": "deep"}).json()
    with TestClient(create_app(settings)) as restarted:
        assert restarted.get(SESSIONS).json() == [row]
        assert restarted.get(f"{SESSIONS}/{uuid4()}").status_code == 404


def test_public_config_omits_key(tmp_path, monkeypatch: pytest.MonkeyPatch):
    key = uuid4().hex
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", key)
    monkeypatch.setenv("LLM_MODEL", "test-model")
    settings = Settings(_env_file=None, database_url=f"sqlite:///{tmp_path / 'config.db'}")
    assert key not in repr(settings)
    with TestClient(create_app(settings)) as api:
        response = api.get(ROOT + "/config")
        assert response.json()["model"] == "test-model"
        assert response.json()["provider"] == "openai"
        assert key not in response.text


def test_internal_errors_do_not_expose_database_details():
    with TestClient(create_app(Settings(_env_file=None, database_url="sqlite:///:memory:"))) as api:
        response = api.post(SESSIONS, json={"question": "private text"})
        assert response.status_code == 500
        assert response.json() == {
            "error": {"code": "internal_error", "message": "Unexpected server error"}
        }
