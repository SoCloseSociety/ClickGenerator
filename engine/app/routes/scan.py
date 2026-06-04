"""Endpoints scan serveur + operations en masse (bulk)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.authz import authorization_reason, is_authorized
from app.bulk import run_bulk
from app.schemas import (
    BulkRequest,
    BulkResult,
    SecurityScanResult,
    ServerScanResult,
)
from app.security_scan import scan_security
from app.server_scan import scan_server

router = APIRouter(tags=["scan"])


class ServerScanRequest(BaseModel):
    url: str
    samples: int | None = None


class UrlRequest(BaseModel):
    url: str


def _gate(url: str) -> None:
    if not is_authorized(url):
        raise HTTPException(status_code=403, detail=authorization_reason(url))


@router.post("/server-scan", response_model=ServerScanResult)
async def server_scan(req: ServerScanRequest) -> ServerScanResult:
    _gate(req.url)
    return await scan_server(req.url, samples=req.samples)


@router.post("/security-scan", response_model=SecurityScanResult)
async def security_scan(req: UrlRequest) -> SecurityScanResult:
    _gate(req.url)
    return await scan_security(req.url)


@router.post("/bulk", response_model=BulkResult)
async def bulk(req: BulkRequest) -> BulkResult:
    for u in req.urls:
        _gate(u)
    return await run_bulk(
        urls=req.urls,
        project_id=req.project_id,
        client_id=req.client_id,
        kind=req.kind,
        concurrency=req.concurrency,
    )
