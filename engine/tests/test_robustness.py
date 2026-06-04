"""Tests robustesse : detection transitoire, semaphore, purge screenshots, CSV."""

from __future__ import annotations

import asyncio
import time

from app.maintenance import purge_screenshots
from app.runner.pool import browser_slot, is_transient


def test_is_transient():
    assert is_transient(Exception("net::ERR_CONNECTION_RESET at ..."))
    assert is_transient(Exception("Timeout 30000ms exceeded"))
    assert not is_transient(Exception("net::ERR_NAME_NOT_RESOLVED"))
    assert not is_transient(ValueError("navigateur inconnu"))


async def test_browser_slot_singleton_and_caps():
    sem1 = browser_slot()
    sem2 = browser_slot()
    assert sem1 is sem2  # singleton
    # On peut acquerir/relacher sans interblocage.
    async with sem1:
        assert isinstance(sem1, asyncio.Semaphore)


def _use_tmp_storage(tmp_path, monkeypatch):
    """Pointe storage_dir sur tmp -> screenshots_dir = tmp/screenshots."""
    from app.config import settings

    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    shots = tmp_path / "screenshots"
    shots.mkdir(parents=True, exist_ok=True)
    return shots


def test_purge_noop_when_disabled(tmp_path, monkeypatch):
    shots = _use_tmp_storage(tmp_path, monkeypatch)
    (shots / "a.png").write_bytes(b"x")
    deleted, remaining = purge_screenshots(older_than_days=0)
    assert deleted == 0
    assert remaining == 1


def test_purge_removes_old(tmp_path, monkeypatch):
    shots = _use_tmp_storage(tmp_path, monkeypatch)
    old = shots / "old.png"
    new = shots / "new.png"
    old.write_bytes(b"x")
    new.write_bytes(b"x")
    # Vieillit "old" de 40 jours.
    forty_days = time.time() - 40 * 86400
    import os

    os.utime(old, (forty_days, forty_days))
    deleted, remaining = purge_screenshots(older_than_days=30)
    assert deleted == 1
    assert remaining == 1
    assert not old.exists()
    assert new.exists()
