"""Audit multi-pages d'un site (decouverte de liens + audit de chaque page)."""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

import httpx
from loguru import logger
from pydantic import BaseModel, Field

from app.audit_service import run_full_audit
from app.schemas import FullAudit

_HREF_RE = re.compile(r'href=["\']([^"\'#]+)["\']', re.IGNORECASE)
_UA = "ClickGeneratorBot"

# Extensions d'assets a exclure de la decouverte de pages (on veut du HTML).
_ASSET_EXT = (
    ".js", ".css", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico",
    ".woff", ".woff2", ".ttf", ".eot", ".json", ".webmanifest", ".xml",
    ".pdf", ".zip", ".mp4", ".webm", ".mp3", ".avif",
)


def _looks_like_page(url: str) -> bool:
    """Heuristique : garde les URLs de pages HTML, ecarte les assets."""
    path = urlparse(url).path.lower()
    return not path.endswith(_ASSET_EXT)


class SiteAuditSummary(BaseModel):
    start_url: str
    pages_audited: int
    avg_perf_score: float | None = None
    avg_seo_score: float | None = None
    total_a11y_violations: int = 0
    total_broken_links: int = 0


class SiteAudit(BaseModel):
    summary: SiteAuditSummary
    pages: list[FullAudit] = Field(default_factory=list)


async def discover_internal_urls(start_url: str, *, max_pages: int) -> list[str]:
    """Recupere la home et extrait jusqu'a `max_pages` URLs internes (home incluse)."""
    base_host = urlparse(start_url).netloc
    found: list[str] = [start_url]
    seen = {start_url.rstrip("/")}
    try:
        async with httpx.AsyncClient(
            timeout=15, follow_redirects=True, headers={"User-Agent": _UA}
        ) as client:
            resp = await client.get(start_url)
        for raw in _HREF_RE.findall(resp.text):
            absolute = urljoin(start_url, raw)
            p = urlparse(absolute)
            if p.scheme not in ("http", "https") or p.netloc != base_host:
                continue
            if not _looks_like_page(absolute):
                continue
            key = absolute.rstrip("/")
            if key in seen:
                continue
            seen.add(key)
            found.append(absolute)
            if len(found) >= max_pages:
                break
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"[site] decouverte impossible sur {start_url}: {exc}")
    return found


async def run_site_audit(
    start_url: str, *, max_pages: int = 5, max_links: int = 25, a11y: bool = True
) -> SiteAudit:
    """Audite la home + les pages internes decouvertes, puis agrege."""
    urls = await discover_internal_urls(start_url, max_pages=max_pages)
    logger.info(f"[site] audit de {len(urls)} page(s) pour {start_url}")

    pages: list[FullAudit] = []
    for url in urls:
        pages.append(await run_full_audit(url, max_links=max_links, a11y=a11y))

    perf_scores = [
        p.perf_rating.get("score") for p in pages if p.perf_rating.get("score") is not None
    ]
    seo_scores = [p.seo.score for p in pages if p.seo and p.seo.score is not None]
    a11y_total = sum(p.a11y.violations_total for p in pages if p.a11y and p.a11y.available)
    broken_total = sum(len(p.seo.links.broken) for p in pages if p.seo)

    summary = SiteAuditSummary(
        start_url=start_url,
        pages_audited=len(pages),
        avg_perf_score=round(sum(perf_scores) / len(perf_scores), 1) if perf_scores else None,
        avg_seo_score=round(sum(seo_scores) / len(seo_scores), 1) if seo_scores else None,
        total_a11y_violations=a11y_total,
        total_broken_links=broken_total,
    )
    return SiteAudit(summary=summary, pages=pages)
