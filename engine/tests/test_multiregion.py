"""Tests Phase 2 : regions + orchestration multi-region (runner mocke)."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app import service
from app.catalog import list_regions, regions_by_codes, upsert_region
from app.database import session_scope
from app.models import Run
from app.schemas import RunMetrics


async def test_upsert_and_list_regions():
    async with session_scope() as s:
        await upsert_region(s, name="Europe Ouest", code="eu-west",
                            proxy_url="http://eu:8080")
        await upsert_region(s, name="US Est", code="us-east")
    async with session_scope() as s:
        regions = await list_regions(s)
        codes = {r.code for r in regions}
    assert {"eu-west", "us-east"} <= codes


async def test_upsert_updates_existing():
    async with session_scope() as s:
        r1 = await upsert_region(s, name="Asie", code="asia", proxy_url="http://a:1")
        first_id = r1.id
    async with session_scope() as s:
        r2 = await upsert_region(s, name="Asie Pacifique", code="asia",
                                 proxy_url="http://a:2")
        assert r2.id == first_id  # meme ligne, pas de doublon
        assert r2.name == "Asie Pacifique"
        assert r2.proxy_url == "http://a:2"


async def test_regions_by_codes_empty_returns_enabled():
    async with session_scope() as s:
        await upsert_region(s, name="On", code="r-on", enabled=True)
        await upsert_region(s, name="Off", code="r-off", enabled=False)
    async with session_scope() as s:
        enabled = await regions_by_codes(s, [])
        codes = {r.code for r in enabled}
    assert "r-on" in codes
    assert "r-off" not in codes


@pytest.fixture
def fake_runner_by_proxy(monkeypatch):
    """LCP varie selon le proxy → permet de tester fastest/slowest."""

    async def _fake(url, *, proxy_url=None, repeats=1, **kwargs):
        # proxy "fast" -> 1000ms, "slow" -> 4000ms, direct -> 2000ms
        lcp = 1000 if proxy_url == "fast" else 4000 if proxy_url == "slow" else 2000
        return RunMetrics(
            url=url, ok=True, http_status=200,
            ttfb_ms=lcp / 5, lcp_ms=lcp, cls=0.01, fcp_ms=lcp * 0.8,
            outbound_ip=f"ip-for-{proxy_url or 'direct'}",
            samples=repeats,
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
        )

    monkeypatch.setattr("app.service.measure_url", _fake)


async def test_run_multi_region_compares(fake_runner_by_proxy):
    async with session_scope() as s:
        await upsert_region(s, name="Fast", code="mr-fast", proxy_url="fast")
        await upsert_region(s, name="Slow", code="mr-slow", proxy_url="slow")

    res = await service.run_multi_region(
        "https://demo.test", region_codes=["mr-fast", "mr-slow"], repeats=2
    )

    assert len(res.regions) == 2
    assert res.fastest_region == "mr-fast"
    assert res.slowest_region == "mr-slow"
    assert res.lcp_spread_ms == 3000  # 4000 - 1000
    # IP sortante distincte par region
    ips = {r.region_code: r.outbound_ip for r in res.regions}
    assert ips["mr-fast"] == "ip-for-fast"

    # Un Run persiste par region, avec region_id renseigne.
    async with session_scope() as s:
        run_ids = [r.run_id for r in res.regions]
        rows = (await s.execute(select(Run).where(Run.id.in_(run_ids)))).scalars().all()
    assert all(r.region_id is not None for r in rows)
    assert all(r.samples == 2 for r in rows)


async def test_run_multi_region_no_regions():
    res = await service.run_multi_region("https://x.test", region_codes=["inexistant"])
    assert res.regions == []
    assert res.fastest_region is None
