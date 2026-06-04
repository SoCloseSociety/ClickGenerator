"""Endpoint de load testing (Phase 4)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.authz import authorization_reason, is_authorized
from app.loadtest import run_load_test
from app.ramp import run_ramp_test
from app.schemas import LoadTestRequest, LoadTestResult, RampRequest, RampResult

router = APIRouter(tags=["loadtest"])


def _gate(url: str) -> None:
    if not is_authorized(url):
        raise HTTPException(status_code=403, detail=authorization_reason(url))


@router.post("/loadtest", response_model=LoadTestResult)
async def loadtest(req: LoadTestRequest) -> LoadTestResult:
    _gate(req.url)
    return await run_load_test(
        req.url,
        concurrency=req.concurrency,
        requests=req.requests,
        duration_s=req.duration_s,
        method=req.method,
    )


@router.post("/loadtest/ramp", response_model=RampResult)
async def loadtest_ramp(req: RampRequest) -> RampResult:
    """Charge progressive : révèle l'asymétrie charge → latence (genou)."""
    _gate(req.url)
    return await run_ramp_test(
        req.url,
        concurrency_steps=req.concurrency_steps,
        requests_per_step=req.requests_per_step,
        method=req.method,
    )
