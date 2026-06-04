"""Planificateur d'audits recurrents (intervalle simple, in-process).

Une boucle asyncio (demarree dans le lifespan FastAPI) verifie periodiquement
les schedules dus et les execute. Pas d'infra externe (ni Redis ni Celery) :
suffisant pour un outil d'agence ; migrable vers Celery/arq plus tard.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from loguru import logger
from sqlalchemy import select

from app.database import session_scope
from app.models import Schedule, ScheduleKind

# Periode de verification de la boucle (secondes).
TICK_SECONDS = 30


def compute_next_run(now: datetime, interval_minutes: int) -> datetime:
    return now + timedelta(minutes=interval_minutes)


def _as_utc(dt: datetime | None) -> datetime | None:
    """SQLite relit les dates en naif : on les considere comme UTC."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def is_due(schedule: Schedule, now: datetime) -> bool:
    if not schedule.enabled:
        return False
    nra = _as_utc(schedule.next_run_at)
    return nra is None or nra <= now


async def _execute(schedule_id: int, kind: ScheduleKind, url: str,
                   target_id: int | None) -> None:
    """Lance l'audit correspondant (imports tardifs pour eviter les cycles)."""
    if kind == ScheduleKind.perf:
        from app.service import run_measurement
        await run_measurement(url, target_id=target_id)
    elif kind == ScheduleKind.site:
        from app.site_audit import run_site_audit
        await run_site_audit(url)
    else:  # audit complet
        from app.audit_service import run_full_audit
        await run_full_audit(url, target_id=target_id)


async def run_due_schedules(now: datetime | None = None) -> int:
    """Execute tous les schedules dus. Retourne le nombre lance."""
    now = now or datetime.now(timezone.utc)
    async with session_scope() as session:
        rows = list((await session.scalars(
            select(Schedule).where(Schedule.enabled.is_(True))
        )).all())
        due = [s for s in rows if is_due(s, now)]
        # On reserve les creneaux (next_run) avant execution pour eviter
        # les double-lancements si un tick chevauche le precedent.
        specs = []
        for s in due:
            specs.append((s.id, s.kind, s.url, s.target_id))
            s.last_run_at = now
            s.next_run_at = compute_next_run(now, s.interval_minutes)

    for sid, kind, url, target_id in specs:
        try:
            await _execute(sid, kind, url, target_id)
            logger.info(f"[scheduler] schedule {sid} ({kind.value}) exécuté : {url}")
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[scheduler] schedule {sid} a échoué : {exc}")
    return len(specs)


async def scheduler_loop(stop: asyncio.Event) -> None:
    """Boucle de fond : verifie les schedules dus toutes les TICK_SECONDS."""
    logger.info("[scheduler] démarré.")
    while not stop.is_set():
        try:
            await run_due_schedules()
        except Exception as exc:  # noqa: BLE001
            logger.error(f"[scheduler] erreur de boucle : {exc}")
        try:
            await asyncio.wait_for(stop.wait(), timeout=TICK_SECONDS)
        except asyncio.TimeoutError:
            pass
    logger.info("[scheduler] arrêté.")
