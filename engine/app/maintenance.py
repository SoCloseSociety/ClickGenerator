"""Maintenance : purge des artefacts anciens (screenshots)."""

from __future__ import annotations

import time
from pathlib import Path

from loguru import logger

from app.config import settings


def purge_screenshots(older_than_days: int | None = None) -> tuple[int, int]:
    """Supprime les screenshots plus vieux que N jours.

    Retourne (supprimes, restants). `older_than_days=0` ne supprime rien.
    """
    days = settings.screenshot_retention_days if older_than_days is None else older_than_days
    directory: Path = settings.screenshots_dir
    if days <= 0 or not directory.exists():
        remaining = sum(1 for p in directory.glob("*.png")) if directory.exists() else 0
        return 0, remaining

    cutoff = time.time() - days * 86400
    deleted = 0
    remaining = 0
    for png in directory.glob("*.png"):
        try:
            if png.stat().st_mtime < cutoff:
                png.unlink()
                deleted += 1
            else:
                remaining += 1
        except OSError as exc:  # noqa: PERF203
            logger.warning(f"[purge] impossible de supprimer {png}: {exc}")
            remaining += 1
    logger.info(f"[purge] {deleted} screenshot(s) supprime(s), {remaining} conserve(s)")
    return deleted, remaining
