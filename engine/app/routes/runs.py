"""Endpoints de mesure (Phase 1)."""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import Run
from app.schemas import RunOut, RunRequest
from app.service import run_measurement

router = APIRouter(prefix="/runs", tags=["runs"])

_CSV_FIELDS = [
    "id", "url", "status", "http_status", "ttfb_ms", "fcp_ms", "lcp_ms",
    "cls", "inp_ms", "load_ms", "requests_count", "samples", "created_at",
]


@router.get("/export.csv")
async def export_csv(
    limit: int = 1000, session: AsyncSession = Depends(get_session)
) -> StreamingResponse:
    """Exporte les runs en CSV (pour Excel / reporting client)."""
    result = await session.execute(
        select(Run).order_by(Run.id.desc()).limit(limit)
    )
    rows = result.scalars().all()
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=_CSV_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow({f: getattr(r, f) for f in _CSV_FIELDS})
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=clickgen-runs.csv"},
    )


@router.post("", response_model=RunOut)
async def create_run(
    req: RunRequest,
    session: AsyncSession = Depends(get_session),
) -> Run:
    """Mesure une URL de maniere synchrone et renvoie le Run cree."""
    run_id, _ = await run_measurement(
        req.url,
        browser_name=req.browser,
        headless=req.headless,
        proxy_url=req.proxy_url,
        screenshot=req.screenshot,
        repeats=req.repeats,
    )
    run = await session.get(Run, run_id)
    return run


@router.get("", response_model=list[RunOut])
async def list_runs(
    limit: int = 50,
    session: AsyncSession = Depends(get_session),
) -> list[Run]:
    """Liste les derniers runs."""
    result = await session.execute(
        select(Run).order_by(Run.id.desc()).limit(limit)
    )
    return list(result.scalars().all())


@router.get("/{run_id}", response_model=RunOut)
async def get_run(
    run_id: int,
    session: AsyncSession = Depends(get_session),
) -> Run:
    run = await session.get(Run, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"run {run_id} introuvable")
    return run
