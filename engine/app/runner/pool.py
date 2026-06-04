"""Limitation de la concurrence des sessions navigateur + retry transitoire.

Sans plafond, lancer N audits/regions en parallele ouvre N Chromium et epuise
la machine (et fausse les metriques). Le semaphore borne les sessions simultanees.
"""

from __future__ import annotations

import asyncio

from app.config import settings

# Cree paresseusement sur la loop courante (compatible asyncio 3.10+).
_semaphore: asyncio.Semaphore | None = None


def browser_slot() -> asyncio.Semaphore:
    """Retourne le semaphore global (cree au 1er appel)."""
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(max(1, settings.max_concurrent_browsers))
    return _semaphore


# Erreurs reseau transitoires qui justifient un retry de navigation.
_TRANSIENT_MARKERS = (
    "ERR_CONNECTION_RESET",
    "ERR_CONNECTION_CLOSED",
    "ERR_TIMED_OUT",
    "ERR_NETWORK_CHANGED",
    "ERR_EMPTY_RESPONSE",
    "Timeout",
    "net::ERR_ABORTED",
)


def is_transient(exc: Exception) -> bool:
    msg = str(exc)
    return any(marker in msg for marker in _TRANSIENT_MARKERS)
