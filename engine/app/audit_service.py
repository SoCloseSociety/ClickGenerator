"""Audit complet d'une URL : perf (CWV) + SEO + accessibilite, en une charge.

Une seule navigation Playwright collecte tout (perf via web-vitals, HTML rendu,
signaux DOM, axe-core), puis on post-traite hors navigateur (extruct, robots,
liens). Le Run de perf est persiste comme d'habitude.
"""

from __future__ import annotations

from datetime import datetime, timezone

from loguru import logger
from playwright.async_api import async_playwright

from app.config import settings
from app.database import session_scope
from app.models import Audit, Run, RunStatus
from app.rating import rate_metrics
from app.runner.browser import _goto_with_retry
from app.runner.metrics import COLLECT_METRICS, INIT_WEB_VITALS
from app.runner.pool import browser_slot
from app.schemas import (
    A11yReport,
    FullAudit,
    RunMetrics,
    SeoReport,
)
from app.seo.a11y import run_a11y
from app.seo.analyze import (
    analyze_meta,
    extract_structured_data,
    find_seo_issues,
    seo_score,
)
from app.seo.dom import DOM_EXTRACT
from app.seo.links import check_links
from app.seo.robots import absolutize_sitemaps, fetch_robots

_SETTLE_MS = 1500


async def run_full_audit(
    url: str,
    *,
    check_links_flag: bool = True,
    max_links: int = 25,
    a11y: bool = True,
    target_id: int | None = None,
) -> FullAudit:
    """Charge l'URL une fois et collecte perf + SEO + a11y."""
    started_at = datetime.now(timezone.utc)
    console_errors: list[str] = []
    http_status: int | None = None
    raw: dict = {}
    html = ""
    dom: dict = {}
    a11y_report: A11yReport | None = None

    logger.info(f"[audit] {url}")

    try:
        async with browser_slot(), async_playwright() as pw:
            browser = await pw.chromium.launch(headless=settings.headless)
            try:
                context = await browser.new_context()
                await context.add_init_script(INIT_WEB_VITALS)
                page = await context.new_page()
                page.on(
                    "console",
                    lambda m: console_errors.append(m.text) if m.type == "error" else None,
                )

                response = await _goto_with_retry(page, url)
                if response is not None:
                    http_status = response.status

                await page.wait_for_timeout(_SETTLE_MS)
                raw = await page.evaluate(COLLECT_METRICS)
                html = await page.content()
                dom = await page.evaluate(DOM_EXTRACT)
                if a11y:
                    a11y_report = await run_a11y(page)
            finally:
                await browser.close()
    except Exception as exc:  # noqa: BLE001
        logger.error(f"[audit] echec {url}: {exc}")
        metrics = RunMetrics(
            url=url, ok=False, error=str(exc),
            started_at=started_at, finished_at=datetime.now(timezone.utc), samples=0,
        )
        run_id = await _persist(metrics)
        fa = FullAudit(
            url=url, ok=False, perf=metrics, perf_rating=rate_metrics(metrics)
        )
        await _persist_audit(fa, target_id, run_id)
        return fa

    # --- Perf ---
    ok = http_status is not None and http_status < 400
    metrics = RunMetrics(
        url=url, ok=ok, http_status=http_status,
        ttfb_ms=raw.get("ttfb_ms"), fcp_ms=raw.get("fcp_ms"),
        lcp_ms=raw.get("lcp_ms"), cls=raw.get("cls"), inp_ms=raw.get("inp_ms"),
        dom_content_loaded_ms=raw.get("dom_content_loaded_ms"),
        load_ms=raw.get("load_ms"), transfer_bytes=raw.get("transfer_bytes"),
        requests_count=raw.get("requests_count"), console_errors=console_errors,
        started_at=started_at, finished_at=datetime.now(timezone.utc), samples=1,
    )
    run_id = await _persist(metrics)

    # --- SEO (post-traitement hors navigateur) ---
    meta = analyze_meta(dom)
    sd = extract_structured_data(html, url)
    hreflang = dom.get("hreflang") or []
    issues = find_seo_issues(meta, sd, hreflang)

    robots = await fetch_robots(url)
    robots = absolutize_sitemaps(url, robots)
    if robots.fetched and not robots.sitemaps:
        issues.append("Aucun sitemap declare dans robots.txt")

    links = await check_links(
        url, dom.get("links") or [], max_links=max_links if check_links_flag else 0
    )
    if links.broken:
        issues.append(f"{len(links.broken)} lien(s) casse(s) detecte(s)")

    seo = SeoReport(
        url=url, meta=meta, structured_data=sd, hreflang=hreflang,
        robots=robots, links=links, issues=issues,
        score=seo_score(meta, sd, len(issues)),
    )

    full = FullAudit(
        url=url, ok=ok, perf=metrics, perf_rating=rate_metrics(metrics),
        seo=seo, a11y=a11y_report,
    )
    await _persist_audit(full, target_id, run_id)
    return full


async def _persist_audit(
    full: FullAudit, target_id: int | None, run_id: int | None
) -> int:
    """Enregistre le resultat d'audit complet (historise)."""
    seo = full.seo
    a = full.a11y
    audit = Audit(
        target_id=target_id,
        run_id=run_id,
        url=full.url,
        ok=full.ok,
        perf_score=full.perf_rating.get("score"),
        seo_score=seo.score if seo else None,
        a11y_violations=a.violations_total if (a and a.available) else None,
        broken_links=len(seo.links.broken) if seo else None,
        issues_count=len(seo.issues) if seo else None,
        data=full.model_dump(mode="json"),
    )
    async with session_scope() as session:
        session.add(audit)
        await session.flush()
        return audit.id


async def _persist(metrics: RunMetrics) -> int:
    run = Run(
        url=metrics.url,
        status=RunStatus.success if metrics.ok else RunStatus.failed,
        browser="chromium",
        started_at=metrics.started_at, finished_at=metrics.finished_at,
        http_status=metrics.http_status, error=metrics.error,
        ttfb_ms=metrics.ttfb_ms, fcp_ms=metrics.fcp_ms, lcp_ms=metrics.lcp_ms,
        cls=metrics.cls, inp_ms=metrics.inp_ms,
        dom_content_loaded_ms=metrics.dom_content_loaded_ms, load_ms=metrics.load_ms,
        transfer_bytes=metrics.transfer_bytes, requests_count=metrics.requests_count,
        samples=metrics.samples, console_errors=metrics.console_errors or None,
    )
    async with session_scope() as session:
        session.add(run)
        await session.flush()
        return run.id
