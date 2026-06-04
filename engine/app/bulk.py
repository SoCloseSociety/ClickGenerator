"""Operations en masse : auditer / scanner / mesurer un lot d'URLs en parallele.

Les URLs peuvent etre fournies directement, ou resolues depuis toutes les
cibles d'un projet ou d'un client. Concurrence bornee (bulk_concurrency).
"""

from __future__ import annotations

import asyncio

from loguru import logger

from app.catalog import list_projects, list_targets
from app.config import settings
from app.database import session_scope
from app.rating import rate_metrics
from app.schemas import BulkItemResult, BulkResult


async def _resolve_urls(
    urls: list[str], project_id: int | None, client_id: int | None
) -> list[str]:
    """Construit la liste d'URLs (directes, ou cibles d'un projet/client)."""
    if urls:
        return list(dict.fromkeys(urls))  # dedup en gardant l'ordre
    resolved: list[str] = []
    async with session_scope() as s:
        if project_id is not None:
            resolved = [t.url for t in await list_targets(s, project_id=project_id)]
        elif client_id is not None:
            for proj in await list_projects(s, client_id=client_id):
                resolved += [t.url for t in await list_targets(s, project_id=proj.id)]
    return list(dict.fromkeys(resolved))


async def _run_one(url: str, kind: str) -> BulkItemResult:
    try:
        if kind == "server":
            from app.server_scan import scan_server
            r = await scan_server(url)
            return BulkItemResult(url=url, ok=r.ok, score=r.score, error=r.error)
        if kind == "perf":
            from app.service import run_measurement
            _, m = await run_measurement(url)
            return BulkItemResult(
                url=url, ok=m.ok, score=rate_metrics(m)["score"], error=m.error
            )
        # defaut : audit complet
        from app.audit_service import run_full_audit
        a = await run_full_audit(url)
        return BulkItemResult(
            url=url, ok=a.ok,
            score=a.perf_rating.get("score"),
            seo_score=a.seo.score if a.seo else None,
            error=a.perf.error,
        )
    except Exception as exc:  # noqa: BLE001
        return BulkItemResult(url=url, ok=False, error=str(exc))


async def run_bulk(
    *,
    urls: list[str] | None = None,
    project_id: int | None = None,
    client_id: int | None = None,
    kind: str = "audit",
    concurrency: int | None = None,
) -> BulkResult:
    """Lance `kind` sur toutes les URLs resolues, en parallele borne."""
    targets = await _resolve_urls(urls or [], project_id, client_id)
    if kind not in ("audit", "server", "perf"):
        kind = "audit"
    limit = concurrency or settings.bulk_concurrency
    sem = asyncio.Semaphore(max(1, limit))
    logger.info(f"[bulk] {kind} sur {len(targets)} URL(s) (concurrence {limit})")

    async def _guarded(u: str) -> BulkItemResult:
        async with sem:
            return await _run_one(u, kind)

    items = await asyncio.gather(*[_guarded(u) for u in targets]) if targets else []
    ok = sum(1 for i in items if i.ok)
    scores = [i.score for i in items if i.score is not None]

    return BulkResult(
        kind=kind,
        total=len(items),
        ok=ok,
        failed=len(items) - ok,
        avg_score=round(sum(scores) / len(scores), 1) if scores else None,
        items=list(items),
    )
