"""Endpoints de planification d'audits recurrents (Phase 5)."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models import Schedule, ScheduleKind
from app.schemas import ScheduleIn, ScheduleOut

router = APIRouter(prefix="/schedules", tags=["schedules"])


def _parse_kind(kind: str) -> ScheduleKind:
    try:
        return ScheduleKind(kind)
    except ValueError:
        raise HTTPException(400, f"kind invalide: {kind} (audit|perf|site)") from None


@router.post("", response_model=ScheduleOut)
async def create_schedule(
    req: ScheduleIn, s: AsyncSession = Depends(get_session)
) -> Schedule:
    sched = Schedule(
        url=req.url,
        target_id=req.target_id,
        kind=_parse_kind(req.kind),
        interval_minutes=req.interval_minutes,
        enabled=req.enabled,
        next_run_at=None,  # du immediatement (1er run au prochain tick)
    )
    s.add(sched)
    await s.flush()
    return sched


@router.get("", response_model=list[ScheduleOut])
async def list_schedules(s: AsyncSession = Depends(get_session)) -> list[Schedule]:
    return list((await s.scalars(select(Schedule).order_by(Schedule.id))).all())


@router.delete("/{schedule_id}")
async def delete_schedule(
    schedule_id: int, s: AsyncSession = Depends(get_session)
) -> dict:
    sched = await s.get(Schedule, schedule_id)
    if sched is None:
        raise HTTPException(404, "schedule introuvable")
    await s.delete(sched)
    return {"deleted": schedule_id}


@router.post("/{schedule_id}/toggle", response_model=ScheduleOut)
async def toggle_schedule(
    schedule_id: int, s: AsyncSession = Depends(get_session)
) -> Schedule:
    sched = await s.get(Schedule, schedule_id)
    if sched is None:
        raise HTTPException(404, "schedule introuvable")
    sched.enabled = not sched.enabled
    return sched


@router.post("/{schedule_id}/run-now")
async def run_now(schedule_id: int, s: AsyncSession = Depends(get_session)) -> dict:
    """Force l'exécution immédiate d'un schedule."""
    from app.scheduler import _execute, compute_next_run

    sched = await s.get(Schedule, schedule_id)
    if sched is None:
        raise HTTPException(404, "schedule introuvable")
    spec = (sched.id, sched.kind, sched.url, sched.target_id)
    now = datetime.now(timezone.utc)
    sched.last_run_at = now
    sched.next_run_at = compute_next_run(now, sched.interval_minutes)
    await s.commit()
    await _execute(*spec)
    return {"ran": schedule_id, "url": sched.url}
