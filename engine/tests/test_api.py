"""Tests de l'API FastAPI (sans navigateur : runner mocke)."""

from datetime import datetime, timezone

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.schemas import RunMetrics


@pytest.fixture
def fake_runner(monkeypatch):
    """Remplace la mesure navigateur par un resultat deterministe."""

    async def _fake(url, **kwargs):
        return RunMetrics(
            url=url,
            ok=True,
            http_status=200,
            ttfb_ms=120,
            fcp_ms=900,
            lcp_ms=1500,
            cls=0.02,
            load_ms=1100,
            requests_count=7,
            samples=kwargs.get("repeats", 1),
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
        )

    # Le service importe measure_url dans son namespace.
    monkeypatch.setattr("app.service.measure_url", _fake)


async def _client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def test_health():
    async with await _client() as c:
        r = await c.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


async def test_create_and_get_run(fake_runner):
    async with await _client() as c:
        r = await c.post("/runs", json={"url": "https://demo.test", "repeats": 3})
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "success"
        assert data["lcp_ms"] == 1500
        assert data["samples"] == 3
        run_id = data["id"]

        r2 = await c.get(f"/runs/{run_id}")
        assert r2.status_code == 200
        assert r2.json()["id"] == run_id


async def test_get_missing_run_404():
    async with await _client() as c:
        r = await c.get("/runs/999999")
    assert r.status_code == 404


async def test_list_runs(fake_runner):
    async with await _client() as c:
        await c.post("/runs", json={"url": "https://a.test"})
        r = await c.get("/runs?limit=5")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


async def test_invalid_repeats_rejected():
    async with await _client() as c:
        r = await c.post("/runs", json={"url": "https://a.test", "repeats": 99})
    assert r.status_code == 422  # validation pydantic (le <= 20)


async def test_export_csv(fake_runner):
    async with await _client() as c:
        await c.post("/runs", json={"url": "https://csv.test"})
        r = await c.get("/runs/export.csv")
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    body = r.text
    assert body.splitlines()[0].startswith("id,url,status")
    assert "csv.test" in body
