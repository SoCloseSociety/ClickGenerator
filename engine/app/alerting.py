"""Alerting : detecte les audits qui franchissent les seuils (Phase 8)."""

from __future__ import annotations

from sqlalchemy import select

from app.config import settings
from app.database import session_scope
from app.models import Audit


def evaluate_audit(audit: Audit, *, perf_min=None, seo_min=None,
                   a11y_max=None, broken_max=None) -> list[str]:
    """Retourne la liste des seuils franchis pour un audit (vide = OK)."""
    perf_min = settings.alert_perf_min if perf_min is None else perf_min
    seo_min = settings.alert_seo_min if seo_min is None else seo_min
    a11y_max = settings.alert_a11y_max if a11y_max is None else a11y_max
    broken_max = settings.alert_broken_links_max if broken_max is None else broken_max

    alerts: list[str] = []
    if not audit.ok:
        alerts.append("audit en échec (page injoignable)")
    if audit.perf_score is not None and audit.perf_score < perf_min:
        alerts.append(f"perf {audit.perf_score} < {perf_min}")
    if audit.seo_score is not None and audit.seo_score < seo_min:
        alerts.append(f"SEO {audit.seo_score} < {seo_min}")
    if audit.a11y_violations is not None and audit.a11y_violations > a11y_max:
        alerts.append(f"a11y {audit.a11y_violations} > {a11y_max}")
    if audit.broken_links is not None and audit.broken_links > broken_max:
        alerts.append(f"{audit.broken_links} lien(s) cassé(s)")
    return alerts


async def recent_alerts(limit: int = 100) -> list[dict]:
    """Scanne les derniers audits et renvoie ceux qui franchissent un seuil."""
    async with session_scope() as session:
        rows = list((await session.scalars(
            select(Audit).order_by(Audit.id.desc()).limit(limit)
        )).all())
    out: list[dict] = []
    for a in rows:
        breaches = evaluate_audit(a)
        if breaches:
            out.append({
                "audit_id": a.id, "url": a.url,
                "perf_score": a.perf_score, "seo_score": a.seo_score,
                "alerts": breaches,
            })
    return out
