"""Tests Phase 5 : catalogue (clients/projets/cibles), persistance audit, scheduler."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app import scheduler
from app.database import session_scope
from app.main import app
from app.models import Audit, Schedule, ScheduleKind
from app.schemas import FullAudit, RunMetrics


async def _client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


# --------- Catalogue CRUD via l'API ---------

async def test_catalog_chain():
    async with await _client() as c:
        r = await c.post("/clients", json={"name": "Client Démo"})
        assert r.status_code == 200
        cid = r.json()["id"]
        assert r.json()["slug"]  # slug auto-généré

        r = await c.post("/projects", json={"client_id": cid, "name": "Site vitrine",
                                            "base_url": "https://demo.test"})
        assert r.status_code == 200
        pid = r.json()["id"]

        r = await c.post("/targets", json={"project_id": pid,
                                           "url": "https://demo.test/", "label": "Home"})
        assert r.status_code == 200

        assert any(p["id"] == pid for p in (await c.get(f"/projects?client_id={cid}")).json())
        assert any(t["project_id"] == pid for t in (await c.get(f"/targets?project_id={pid}")).json())


async def test_project_requires_existing_client():
    async with await _client() as c:
        r = await c.post("/projects", json={"client_id": 999999, "name": "x"})
    assert r.status_code == 404


async def test_unique_slugs():
    async with await _client() as c:
        a = (await c.post("/clients", json={"name": "Même Nom"})).json()
        b = (await c.post("/clients", json={"name": "Même Nom"})).json()
    assert a["slug"] != b["slug"]


# --------- Persistance d'audit ---------

async def test_persist_audit():
    from app.audit_service import _persist_audit
    from app.rating import rate_metrics

    m = RunMetrics(url="https://p.test", ok=True, lcp_ms=2000, cls=0.05,
                   ttfb_ms=300, http_status=200)
    full = FullAudit(url="https://p.test", ok=True, perf=m, perf_rating=rate_metrics(m))
    aid = await _persist_audit(full, None, None)

    async with session_scope() as s:
        row = await s.get(Audit, aid)
        assert row.url == "https://p.test"
        assert row.perf_score == rate_metrics(m)["score"]
        assert row.data["perf"]["lcp_ms"] == 2000


# --------- Scheduler ---------

def test_compute_next_run():
    now = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    assert scheduler.compute_next_run(now, 60) == now + timedelta(hours=1)


def test_is_due():
    now = datetime.now(timezone.utc)
    past = Schedule(url="x", enabled=True, next_run_at=now - timedelta(minutes=1))
    future = Schedule(url="x", enabled=True, next_run_at=now + timedelta(minutes=10))
    never = Schedule(url="x", enabled=True, next_run_at=None)
    off = Schedule(url="x", enabled=False, next_run_at=None)
    assert scheduler.is_due(past, now)
    assert scheduler.is_due(never, now)
    assert not scheduler.is_due(future, now)
    assert not scheduler.is_due(off, now)


async def test_run_due_schedules(monkeypatch):
    ran: list[str] = []

    async def _fake_execute(sid, kind, url, target_id):
        ran.append(url)

    monkeypatch.setattr(scheduler, "_execute", _fake_execute)

    async with session_scope() as s:
        s.add(Schedule(url="https://due.test", kind=ScheduleKind.audit,
                       interval_minutes=60, enabled=True, next_run_at=None))
        s.add(Schedule(url="https://later.test", kind=ScheduleKind.audit,
                       interval_minutes=60, enabled=True,
                       next_run_at=datetime.now(timezone.utc) + timedelta(hours=1)))

    n = await scheduler.run_due_schedules()
    assert n >= 1
    assert "https://due.test" in ran
    assert "https://later.test" not in ran

    # le schedule dû a maintenant un next_run_at futur (créneau réservé)
    async with session_scope() as s:
        due = (await s.scalars(
            select(Schedule).where(Schedule.url == "https://due.test")
        )).first()
        assert due.next_run_at is not None
        assert due.last_run_at is not None
