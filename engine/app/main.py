"""Point d'entree FastAPI du moteur ClickGenerator.

Lancer :
    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger

from app import __version__
from app.config import settings
from app.database import init_db
from app.routes import (
    audit,
    catalog,
    loadtest,
    regions,
    runs,
    scan,
    schedules,
    site,
)

_STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Demarrage engine v{__version__} (db={settings.database_url})")
    await init_db()

    stop = asyncio.Event()
    task: asyncio.Task | None = None
    if settings.scheduler_enabled:
        from app.scheduler import scheduler_loop
        task = asyncio.create_task(scheduler_loop(stop))

    yield

    if task is not None:
        stop.set()
        await task
    logger.info("Arret engine.")


app = FastAPI(
    title="ClickGenerator Engine",
    version=__version__,
    description="Load testing & synthetic monitoring multi-region.",
    lifespan=lifespan,
)

app.include_router(runs.router)
app.include_router(regions.router)
app.include_router(audit.router)
app.include_router(loadtest.router)
app.include_router(site.router)
app.include_router(catalog.router)
app.include_router(schedules.router)
app.include_router(scan.router)


@app.get("/health", tags=["meta"])
async def health() -> dict:
    return {"status": "ok", "version": __version__, "browser": settings.browser}


@app.get("/config", tags=["meta"])
async def config() -> dict:
    """Reglages effectifs (sans secret : l'URL DB est masquee)."""
    return {
        "version": __version__,
        "browser": settings.browser,
        "headless": settings.headless,
        "nav_timeout_ms": settings.nav_timeout_ms,
        "nav_retries": settings.nav_retries,
        "max_concurrent_browsers": settings.max_concurrent_browsers,
        "bulk_concurrency": settings.bulk_concurrency,
        "server_scan_samples": settings.server_scan_samples,
        "screenshot_retention_days": settings.screenshot_retention_days,
        "scheduler_enabled": settings.scheduler_enabled,
        "database": settings.database_url.split("://", 1)[0],  # type seulement
        "log_level": settings.log_level,
    }


@app.get("/", include_in_schema=False)
async def dashboard() -> FileResponse:
    """Sert le dashboard web."""
    return FileResponse(_STATIC_DIR / "index.html")


# Assets statiques eventuels (favicon, etc.).
app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")
