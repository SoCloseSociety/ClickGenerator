"""robots.txt : recuperation + parsing (protego)."""

from __future__ import annotations

from urllib.parse import urljoin, urlparse

import httpx
from loguru import logger
from protego import Protego

from app.schemas import RobotsInfo

_UA = "ClickGeneratorBot"


async def fetch_robots(url: str, *, timeout: float = 10.0) -> RobotsInfo:
    """Telecharge /robots.txt du domaine et l'analyse."""
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    try:
        async with httpx.AsyncClient(
            timeout=timeout, follow_redirects=True
        ) as client:
            resp = await client.get(robots_url, headers={"User-Agent": _UA})
        if resp.status_code >= 400:
            return RobotsInfo(fetched=False)
        rp = Protego.parse(resp.text)
        homepage = f"{parsed.scheme}://{parsed.netloc}/"
        return RobotsInfo(
            fetched=True,
            can_fetch_homepage=rp.can_fetch(homepage, _UA),
            sitemaps=list(rp.sitemaps),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"[seo] robots.txt illisible ({robots_url}): {exc}")
        return RobotsInfo(fetched=False)


def absolutize_sitemaps(base_url: str, info: RobotsInfo) -> RobotsInfo:
    info.sitemaps = [urljoin(base_url, s) for s in info.sitemaps]
    return info
