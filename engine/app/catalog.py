"""Acces CRUD aux entites de catalogue (Region, Client, Project, Target)."""

from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Client, Project, Region, Target


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "client"


async def upsert_region(
    session: AsyncSession,
    *,
    name: str,
    code: str,
    proxy_url: str | None = None,
    enabled: bool = True,
) -> Region:
    """Cree la region ou met a jour celle qui porte ce code."""
    existing = await session.scalar(select(Region).where(Region.code == code))
    if existing is None:
        region = Region(name=name, code=code, proxy_url=proxy_url, enabled=enabled)
        session.add(region)
        await session.flush()
        return region
    existing.name = name
    existing.proxy_url = proxy_url
    existing.enabled = enabled
    await session.flush()
    return existing


async def list_regions(
    session: AsyncSession, *, only_enabled: bool = False
) -> list[Region]:
    stmt = select(Region).order_by(Region.code)
    if only_enabled:
        stmt = stmt.where(Region.enabled.is_(True))
    return list((await session.scalars(stmt)).all())


async def regions_by_codes(
    session: AsyncSession, codes: list[str]
) -> list[Region]:
    if not codes:
        return await list_regions(session, only_enabled=True)
    stmt = select(Region).where(Region.code.in_(codes)).order_by(Region.code)
    return list((await session.scalars(stmt)).all())


# --------------------------- Clients ---------------------------


async def create_client(
    session: AsyncSession, *, name: str, slug: str | None = None
) -> Client:
    base = slug or slugify(name)
    # Garantit l'unicite du slug.
    candidate, n = base, 1
    while await session.scalar(select(Client).where(Client.slug == candidate)):
        n += 1
        candidate = f"{base}-{n}"
    client = Client(name=name, slug=candidate)
    session.add(client)
    await session.flush()
    return client


async def list_clients(session: AsyncSession) -> list[Client]:
    return list((await session.scalars(select(Client).order_by(Client.name))).all())


# --------------------------- Projets ---------------------------


async def create_project(
    session: AsyncSession, *, client_id: int, name: str, base_url: str | None = None
) -> Project:
    project = Project(client_id=client_id, name=name, base_url=base_url)
    session.add(project)
    await session.flush()
    return project


async def list_projects(
    session: AsyncSession, *, client_id: int | None = None
) -> list[Project]:
    stmt = select(Project).order_by(Project.id)
    if client_id is not None:
        stmt = stmt.where(Project.client_id == client_id)
    return list((await session.scalars(stmt)).all())


# --------------------------- Cibles (URLs) ---------------------------


async def create_target(
    session: AsyncSession, *, project_id: int, url: str, label: str | None = None
) -> Target:
    target = Target(project_id=project_id, url=url, label=label)
    session.add(target)
    await session.flush()
    return target


async def list_targets(
    session: AsyncSession, *, project_id: int | None = None
) -> list[Target]:
    stmt = select(Target).order_by(Target.id)
    if project_id is not None:
        stmt = stmt.where(Target.project_id == project_id)
    return list((await session.scalars(stmt)).all())
