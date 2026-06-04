"""Endpoint d'audit complet (perf + SEO + a11y) — Phase 3."""

from __future__ import annotations

from fastapi import APIRouter

from app.audit_service import run_full_audit
from app.schemas import AuditRequest, FullAudit

router = APIRouter(tags=["audit"])


@router.post("/audit", response_model=FullAudit)
async def audit(req: AuditRequest) -> FullAudit:
    return await run_full_audit(
        req.url,
        check_links_flag=req.check_links,
        max_links=req.max_links,
        a11y=req.a11y,
    )
