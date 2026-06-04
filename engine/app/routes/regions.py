"""Endpoints regions + mesure multi-region (Phase 2)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app import catalog
from app.database import get_session
from app.models import Region
from app.schemas import (
    MultiRegionRequest,
    MultiRegionResult,
    RegionIn,
    RegionOut,
)
from app.service import run_multi_region

router = APIRouter(tags=["regions"])


@router.post("/regions", response_model=RegionOut)
async def create_region(
    req: RegionIn, session: AsyncSession = Depends(get_session)
) -> Region:
    return await catalog.upsert_region(
        session,
        name=req.name,
        code=req.code,
        proxy_url=req.proxy_url,
        enabled=req.enabled,
    )


@router.get("/regions", response_model=list[RegionOut])
async def list_regions(
    only_enabled: bool = False, session: AsyncSession = Depends(get_session)
) -> list[Region]:
    return await catalog.list_regions(session, only_enabled=only_enabled)


@router.post("/runs/multi-region", response_model=MultiRegionResult)
async def multi_region_run(req: MultiRegionRequest) -> MultiRegionResult:
    return await run_multi_region(
        req.url,
        region_codes=req.region_codes,
        repeats=req.repeats,
        screenshot=req.screenshot,
    )
