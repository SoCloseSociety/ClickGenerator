"""Service : orchestre la mesure d'une URL et persiste le Run."""

from __future__ import annotations

import asyncio

from app.catalog import regions_by_codes
from app.database import session_scope
from app.models import Run, RunStatus
from app.rating import rate_metrics
from app.runner import measure_url
from app.schemas import (
    MultiRegionResult,
    RegionResult,
    RunMetrics,
)


async def run_measurement(
    url: str,
    *,
    target_id: int | None = None,
    region_id: int | None = None,
    browser_name: str | None = None,
    headless: bool | None = None,
    proxy_url: str | None = None,
    screenshot: bool = True,
    repeats: int = 1,
) -> tuple[int, RunMetrics]:
    """Mesure l'URL puis enregistre le Run. Retourne (run_id, metrics)."""
    metrics = await measure_url(
        url,
        browser_name=browser_name,
        headless=headless,
        proxy_url=proxy_url,
        screenshot=screenshot,
        repeats=repeats,
    )

    run = Run(
        target_id=target_id,
        region_id=region_id,
        url=url,
        status=RunStatus.success if metrics.ok else RunStatus.failed,
        browser=browser_name or "chromium",
        started_at=metrics.started_at,
        finished_at=metrics.finished_at,
        http_status=metrics.http_status,
        error=metrics.error,
        ttfb_ms=metrics.ttfb_ms,
        fcp_ms=metrics.fcp_ms,
        lcp_ms=metrics.lcp_ms,
        cls=metrics.cls,
        inp_ms=metrics.inp_ms,
        dom_content_loaded_ms=metrics.dom_content_loaded_ms,
        load_ms=metrics.load_ms,
        transfer_bytes=metrics.transfer_bytes,
        requests_count=metrics.requests_count,
        samples=metrics.samples,
        console_errors=metrics.console_errors or None,
        outbound_ip=metrics.outbound_ip,
        screenshot_path=metrics.screenshot_path,
    )

    async with session_scope() as session:
        session.add(run)
        await session.flush()
        run_id = run.id

    return run_id, metrics


async def run_multi_region(
    url: str,
    *,
    region_codes: list[str] | None = None,
    repeats: int = 1,
    screenshot: bool = False,
) -> MultiRegionResult:
    """Mesure `url` depuis plusieurs regions (proxies) en concurrence et compare.

    Chaque region produit un Run persiste (avec region_id) ; on renvoie la
    synthese comparative (plus rapide / plus lent / ecart de LCP).
    """
    async with session_scope() as session:
        regions = await regions_by_codes(session, region_codes or [])
        # On detache les infos region avant de sortir de la session.
        region_specs = [
            (r.id, r.code, r.name, r.proxy_url) for r in regions
        ]

    if not region_specs:
        return MultiRegionResult(url=url, regions=[])

    async def _one(spec: tuple) -> RegionResult:
        region_id, code, name, proxy_url = spec
        run_id, metrics = await run_measurement(
            url,
            region_id=region_id,
            proxy_url=proxy_url,
            screenshot=screenshot,
            repeats=repeats,
        )
        score = rate_metrics(metrics)["score"]
        return RegionResult(
            region_code=code,
            region_name=name,
            run_id=run_id,
            ok=metrics.ok,
            outbound_ip=metrics.outbound_ip,
            http_status=metrics.http_status,
            ttfb_ms=metrics.ttfb_ms,
            lcp_ms=metrics.lcp_ms,
            cls=metrics.cls,
            score=score,
            error=metrics.error,
        )

    # Concurrence : toutes les regions en parallele.
    results = await asyncio.gather(*[_one(s) for s in region_specs])

    # Synthese comparative (sur les regions qui ont un LCP).
    lcps = [(r.region_code, r.lcp_ms) for r in results if r.lcp_ms is not None]
    fastest = slowest = None
    spread = None
    if lcps:
        fastest = min(lcps, key=lambda t: t[1])[0]
        slowest = max(lcps, key=lambda t: t[1])[0]
        spread = max(v for _, v in lcps) - min(v for _, v in lcps)

    return MultiRegionResult(
        url=url,
        regions=results,
        fastest_region=fastest,
        slowest_region=slowest,
        lcp_spread_ms=spread,
    )
