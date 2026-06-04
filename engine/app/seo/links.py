"""Verification de liens (cassés) par requetes HEAD concurrentes."""

from __future__ import annotations

import asyncio
from urllib.parse import urlparse

import httpx

from app.schemas import LinksReport

_UA = "ClickGeneratorBot"


def classify_links(base_url: str, hrefs: list[str]) -> tuple[list[str], list[str]]:
    """Separe liens internes / externes (http(s) uniquement, dedupliques)."""
    base_host = urlparse(base_url).netloc
    internal: list[str] = []
    external: list[str] = []
    seen: set[str] = set()
    for href in hrefs:
        if not href or href in seen:
            continue
        p = urlparse(href)
        if p.scheme not in ("http", "https"):
            continue
        seen.add(href)
        (internal if p.netloc == base_host else external).append(href)
    return internal, external


async def check_links(
    base_url: str, hrefs: list[str], *, max_links: int = 25, timeout: float = 10.0
) -> LinksReport:
    """HEAD-check d'un echantillon de liens, signale les 4xx/5xx."""
    internal, external = classify_links(base_url, hrefs)
    report = LinksReport(
        total=len(internal) + len(external),
        internal=len(internal),
        external=len(external),
    )
    if max_links <= 0:
        return report

    # On privilegie les liens internes (priorite SEO).
    to_check = (internal + external)[:max_links]
    report.checked = len(to_check)

    async with httpx.AsyncClient(
        timeout=timeout, follow_redirects=True, headers={"User-Agent": _UA}
    ) as client:

        async def _check(link: str) -> None:
            try:
                resp = await client.head(link)
                # Certains serveurs refusent HEAD -> retenter en GET.
                if resp.status_code in (405, 501):
                    resp = await client.get(link)
                if resp.status_code >= 400:
                    report.broken.append({"url": link, "status": resp.status_code})
            except Exception as exc:  # noqa: BLE001
                report.broken.append({"url": link, "status": str(exc)[:60]})

        await asyncio.gather(*[_check(u) for u in to_check])

    return report
