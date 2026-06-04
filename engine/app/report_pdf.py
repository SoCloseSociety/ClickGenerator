"""Generation de PDF a partir du rapport HTML (via Playwright page.pdf)."""

from __future__ import annotations

import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

from app.runner.pool import browser_slot


async def html_to_pdf(html: str, path: str | None = None) -> str:
    """Rend un HTML en PDF A4. Retourne le chemin du fichier."""
    if path is None:
        path = tempfile.mktemp(suffix=".pdf")  # noqa: S306 — fichier ephemere local
    async with browser_slot(), async_playwright() as pw:
        browser = await pw.chromium.launch()
        try:
            page = await browser.new_page()
            await page.set_content(html, wait_until="load")
            await page.pdf(
                path=path, format="A4", print_background=True,
                margin={"top": "12mm", "bottom": "12mm",
                        "left": "10mm", "right": "10mm"},
            )
        finally:
            await browser.close()
    return path


async def site_report_pdf(site_audit, path: str | None = None) -> str:
    """Rend un SiteAudit en PDF (rapport client)."""
    from app.report import render_site_report

    html = render_site_report(site_audit)
    return await html_to_pdf(html, path)


def report_bytes(path: str) -> bytes:
    return Path(path).read_bytes()
