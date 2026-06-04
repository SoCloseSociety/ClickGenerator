"""Endpoints CRUD du catalogue : Clients -> Projets -> Cibles + audits (Phase 5)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import catalog
from app.database import get_session
from app.models import Audit, Client, Project, Target
from app.schemas import (
    AuditOut,
    ClientIn,
    ClientOut,
    ProjectIn,
    ProjectOut,
    TargetIn,
    TargetOut,
)

router = APIRouter(tags=["catalog"])


# --- Clients ---
@router.post("/clients", response_model=ClientOut)
async def create_client(req: ClientIn, s: AsyncSession = Depends(get_session)) -> Client:
    return await catalog.create_client(s, name=req.name, slug=req.slug)


@router.get("/clients", response_model=list[ClientOut])
async def list_clients(s: AsyncSession = Depends(get_session)) -> list[Client]:
    return await catalog.list_clients(s)


# --- Projets ---
@router.post("/projects", response_model=ProjectOut)
async def create_project(req: ProjectIn, s: AsyncSession = Depends(get_session)) -> Project:
    if not await s.get(Client, req.client_id):
        raise HTTPException(404, f"client {req.client_id} introuvable")
    return await catalog.create_project(
        s, client_id=req.client_id, name=req.name, base_url=req.base_url
    )


@router.get("/projects", response_model=list[ProjectOut])
async def list_projects(
    client_id: int | None = None, s: AsyncSession = Depends(get_session)
) -> list[Project]:
    return await catalog.list_projects(s, client_id=client_id)


# --- Cibles ---
@router.post("/targets", response_model=TargetOut)
async def create_target(req: TargetIn, s: AsyncSession = Depends(get_session)) -> Target:
    if not await s.get(Project, req.project_id):
        raise HTTPException(404, f"projet {req.project_id} introuvable")
    return await catalog.create_target(
        s, project_id=req.project_id, url=req.url, label=req.label
    )


@router.get("/targets", response_model=list[TargetOut])
async def list_targets(
    project_id: int | None = None, s: AsyncSession = Depends(get_session)
) -> list[Target]:
    return await catalog.list_targets(s, project_id=project_id)


# --- Historique d'audits ---
@router.get("/audits", response_model=list[AuditOut])
async def list_audits(
    target_id: int | None = None,
    limit: int = 50,
    s: AsyncSession = Depends(get_session),
) -> list[Audit]:
    stmt = select(Audit).order_by(Audit.id.desc()).limit(limit)
    if target_id is not None:
        stmt = stmt.where(Audit.target_id == target_id)
    return list((await s.scalars(stmt)).all())


# --- Alertes (seuils franchis) ---
@router.get("/alerts")
async def list_alerts(limit: int = 100) -> list[dict]:
    from app.alerting import recent_alerts
    return await recent_alerts(limit=limit)
