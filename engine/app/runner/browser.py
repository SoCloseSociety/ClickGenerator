"""Mesure d'une URL via Playwright (async).

Retourne un objet RunMetrics : Core Web Vitals, TTFB, temps de chargement,
poids transfere, erreurs console, screenshot, IP sortante (si proxy).

Supporte plusieurs passes (`repeats`) : on relance N fois la mesure et on
agrege par la mediane pour obtenir des donnees stables et fiables.
"""

from __future__ import annotations

import re
import statistics
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

from loguru import logger
from playwright.async_api import Browser, async_playwright

from app.config import settings
from app.runner.metrics import COLLECT_METRICS, INIT_WEB_VITALS
from app.runner.pool import browser_slot, is_transient
from app.schemas import RunMetrics

# Temps de stabilisation apres 'load' pour laisser LCP/CLS se figer (ms).
_SETTLE_MS = 1500


def _safe_filename(url: str) -> str:
    host = urlparse(url).netloc or "page"
    host = re.sub(r"[^a-zA-Z0-9._-]", "_", host)
    return f"{host}_{int(time.time() * 1000)}.png"


def _median(values: list[float | None]) -> float | None:
    clean = [v for v in values if v is not None]
    return statistics.median(clean) if clean else None


async def measure_url(
    url: str,
    *,
    browser_name: str | None = None,
    headless: bool | None = None,
    proxy_url: str | None = None,
    screenshot: bool = True,
    repeats: int = 1,
) -> RunMetrics:
    """Charge `url` dans un navigateur reel et collecte les metriques.

    Si `repeats > 1`, lance plusieurs passes et renvoie l'agregat (mediane).
    Le navigateur est lance une seule fois (rapide) et toujours referme.
    """
    browser_name = browser_name or settings.browser
    headless = settings.headless if headless is None else headless
    repeats = max(1, repeats)

    logger.info(
        f"[runner] mesure {url} ({browser_name}, headless={headless}, "
        f"repeats={repeats})"
    )

    started_at = datetime.now(timezone.utc)

    try:
        # Plafonne le nombre de navigateurs simultanes (multi-region / batch).
        async with browser_slot(), async_playwright() as pw:
            browser_type = getattr(pw, browser_name, None)
            if browser_type is None:
                raise ValueError(f"navigateur inconnu: {browser_name!r}")

            launch_kwargs: dict = {"headless": headless}
            if proxy_url:
                launch_kwargs["proxy"] = {"server": proxy_url}

            browser = await browser_type.launch(**launch_kwargs)
            try:
                samples: list[RunMetrics] = []
                for i in range(repeats):
                    # Screenshot/IP seulement a la derniere passe (cout).
                    is_last = i == repeats - 1
                    sample = await _measure_in_context(
                        browser,
                        url,
                        proxy_url=proxy_url,
                        screenshot=screenshot and is_last,
                        fetch_ip=is_last and bool(proxy_url),
                    )
                    samples.append(sample)
            finally:
                await browser.close()

        return _aggregate(url, samples, started_at)

    except Exception as exc:  # noqa: BLE001 — on remonte toute erreur en resultat
        logger.error(f"[runner] echec {url}: {exc}")
        return RunMetrics(
            url=url,
            ok=False,
            error=str(exc),
            started_at=started_at,
            finished_at=datetime.now(timezone.utc),
            samples=0,
        )


async def _goto_with_retry(page, url: str):
    """Navigue avec retry sur erreur reseau transitoire."""
    attempts = max(1, settings.nav_retries + 1)
    last_exc: Exception | None = None
    for attempt in range(attempts):
        try:
            return await page.goto(
                url, wait_until="load", timeout=settings.nav_timeout_ms
            )
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if attempt + 1 < attempts and is_transient(exc):
                logger.warning(f"[runner] retry {attempt + 1}/{attempts - 1} {url}: {exc}")
                await page.wait_for_timeout(500)
                continue
            raise
    raise last_exc  # pragma: no cover


async def _measure_in_context(
    browser: Browser,
    url: str,
    *,
    proxy_url: str | None,
    screenshot: bool,
    fetch_ip: bool,
) -> RunMetrics:
    """Une passe de mesure dans un contexte navigateur neuf."""
    started_at = datetime.now(timezone.utc)
    console_errors: list[str] = []
    http_status: int | None = None

    context = await browser.new_context()
    await context.add_init_script(INIT_WEB_VITALS)
    page = await context.new_page()

    def _on_console(msg) -> None:
        if msg.type == "error":
            console_errors.append(msg.text)

    page.on("console", _on_console)
    page.on("pageerror", lambda exc: console_errors.append(str(exc)))

    try:
        response = await _goto_with_retry(page, url)
        if response is not None:
            http_status = response.status

        await page.wait_for_timeout(_SETTLE_MS)
        raw = await page.evaluate(COLLECT_METRICS)

        screenshot_path: str | None = None
        if screenshot:
            path = settings.screenshots_dir / _safe_filename(url)
            await page.screenshot(path=str(path), full_page=False)
            screenshot_path = str(path)

        outbound_ip = await _fetch_outbound_ip(page) if fetch_ip else None

        ok = http_status is not None and http_status < 400
        return RunMetrics(
            url=url,
            ok=ok,
            http_status=http_status,
            ttfb_ms=raw.get("ttfb_ms"),
            fcp_ms=raw.get("fcp_ms"),
            lcp_ms=raw.get("lcp_ms"),
            cls=raw.get("cls"),
            inp_ms=raw.get("inp_ms"),
            dom_content_loaded_ms=raw.get("dom_content_loaded_ms"),
            load_ms=raw.get("load_ms"),
            transfer_bytes=raw.get("transfer_bytes"),
            requests_count=raw.get("requests_count"),
            console_errors=console_errors,
            outbound_ip=outbound_ip,
            screenshot_path=screenshot_path,
            started_at=started_at,
            finished_at=datetime.now(timezone.utc),
            samples=1,
        )
    finally:
        await context.close()


def _aggregate(
    url: str, samples: list[RunMetrics], started_at: datetime
) -> RunMetrics:
    """Agrege N passes par la mediane. Renvoie un RunMetrics unique."""
    if not samples:
        return RunMetrics(
            url=url, ok=False, error="aucune passe reussie", samples=0
        )

    last = samples[-1]
    all_errors: list[str] = []
    for s in samples:
        all_errors.extend(s.console_errors)

    return RunMetrics(
        url=url,
        ok=all(s.ok for s in samples),
        http_status=last.http_status,
        ttfb_ms=_median([s.ttfb_ms for s in samples]),
        fcp_ms=_median([s.fcp_ms for s in samples]),
        lcp_ms=_median([s.lcp_ms for s in samples]),
        cls=_median([s.cls for s in samples]),
        inp_ms=_median([s.inp_ms for s in samples]),
        dom_content_loaded_ms=_median([s.dom_content_loaded_ms for s in samples]),
        load_ms=_median([s.load_ms for s in samples]),
        transfer_bytes=int(_median([s.transfer_bytes for s in samples]) or 0)
        or None,
        requests_count=last.requests_count,
        console_errors=all_errors,
        outbound_ip=last.outbound_ip,
        screenshot_path=last.screenshot_path,
        started_at=started_at,
        finished_at=datetime.now(timezone.utc),
        samples=len(samples),
    )


async def _fetch_outbound_ip(page) -> str | None:
    """Verifie l'IP sortante reelle (utile pour valider un proxy region)."""
    try:
        return await page.evaluate(
            "() => fetch('https://api.ipify.org?format=json')"
            ".then(r => r.json()).then(d => d.ip).catch(() => null)"
        )
    except Exception:  # noqa: BLE001
        return None
