"""Fixtures de test : base SQLite isolee, recreee a chaque session."""

from __future__ import annotations

import os
from pathlib import Path

# IMPORTANT : configurer l'env AVANT tout import de l'app (settings est cache).
_TEST_DB = Path(__file__).resolve().parent / "test_clickgen.sqlite3"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DB}"
os.environ["HEADLESS"] = "true"
os.environ["LOG_LEVEL"] = "WARNING"

import pytest  # noqa: E402

from app.database import engine, init_db  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
async def _setup_db():
    """Cree un schema propre pour la session de test."""
    if _TEST_DB.exists():
        _TEST_DB.unlink()
    await init_db()
    yield
    await engine.dispose()
    if _TEST_DB.exists():
        _TEST_DB.unlink()
