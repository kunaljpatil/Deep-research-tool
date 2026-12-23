from fastapi.testclient import TestClient

from backend.app.database.connection import init_db
from backend.app.main import app


def test_health_and_not_found(monkeypatch):
    init_db()
    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["database"] == "connected"

        nf = client.get("/api/research/nonexistent-id")
        assert nf.status_code == 404
        assert nf.json()["error"] == "research_not_found"


def test_validation_error_on_short_topic():
    init_db()
    with TestClient(app) as client:
        resp = client.post("/api/research", json={"topic": "ab"})
        assert resp.status_code == 422
        assert resp.json()["error"] == "validation_error"


def test_create_research_and_list_with_mocked_orchestrator(monkeypatch):
    init_db()
    from backend.app.api.routes import research as research_route

    started = []

    def fake_start_job(research_id, topic, max_sources=None, max_revisions=None):
        started.append((research_id, topic))

    monkeypatch.setattr(research_route.orchestrator, "start_job", fake_start_job)

    with TestClient(app) as client:
        resp = client.post(
            "/api/research",
            json={"topic": "Solid-state battery commercialization"},
        )
        assert resp.status_code == 202
        body = resp.json()
        rid = body["research_id"]
        assert body["status"] == "queued"
        assert body["stream_url"] == f"/api/research/{rid}/stream"
        assert len(started) == 1

        detail = client.get(f"/api/research/{rid}")
        assert detail.status_code == 200
        assert detail.json()["topic"] == "Solid-state battery commercialization"

        listing = client.get("/api/research")
        assert listing.status_code == 200
        assert any(item["research_id"] == rid for item in listing.json())
