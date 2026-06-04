"""Endpoint d'audit multi-pages d'un site (Phase 7)."""

from __future__ import annotations

import os

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.site_audit import SiteAudit, run_site_audit

router = APIRouter(tags=["site"])


class SiteAuditRequest(BaseModel):
    url: str
    max_pages: int = Field(default=5, ge=1, le=50)
    max_links: int = Field(default=25, ge=0, le=200)
    a11y: bool = True


@router.post("/site-audit", response_model=SiteAudit)
async def site_audit(req: SiteAuditRequest) -> SiteAudit:
    return await run_site_audit(
        req.url, max_pages=req.max_pages, max_links=req.max_links, a11y=req.a11y
    )


@router.post("/site-audit/pdf")
async def site_audit_pdf(req: SiteAuditRequest) -> StreamingResponse:
    """Audit multi-pages -> rapport PDF téléchargeable (Phase 7)."""
    from app.report_pdf import report_bytes, site_report_pdf

    audit = await run_site_audit(
        req.url, max_pages=req.max_pages, max_links=req.max_links, a11y=req.a11y
    )
    path = await site_report_pdf(audit)
    data = report_bytes(path)
    try:
        os.unlink(path)
    except OSError:
        pass
    return StreamingResponse(
        iter([data]), media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=clickgen-report.pdf"},
    )
