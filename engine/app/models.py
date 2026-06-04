"""Modele de donnees (Phase 0).

Hierarchie : Client -> Project -> Target(URL).
Un Run = une execution de mesure sur une URL (optionnellement depuis une Region).
Les Region porteront les proxies multi-region (utilise des la Phase 2).
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RunStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    success = "success"
    failed = "failed"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Client(Base, TimestampMixin):
    """Un client de l'agence (tu en as ~150)."""

    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True)

    projects: Mapped[list["Project"]] = relationship(
        back_populates="client", cascade="all, delete-orphan"
    )


class Project(Base, TimestampMixin):
    """Un site / une campagne rattache(e) a un client."""

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)

    client: Mapped["Client"] = relationship(back_populates="projects")
    targets: Mapped[list["Target"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class Target(Base, TimestampMixin):
    """Une URL precise a mesurer dans un projet."""

    __tablename__ = "targets"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    label: Mapped[str | None] = mapped_column(String(255), nullable=True)

    project: Mapped["Project"] = relationship(back_populates="targets")
    runs: Mapped[list["Run"]] = relationship(back_populates="target")


class Region(Base, TimestampMixin):
    """Une region d'execution (proxy associe). Pleinement utilisee en Phase 2."""

    __tablename__ = "regions"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    proxy_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    enabled: Mapped[bool] = mapped_column(default=True)

    runs: Mapped[list["Run"]] = relationship(back_populates="region")


class Run(Base, TimestampMixin):
    """Une execution de mesure sur une URL (resultat = les metriques ci-dessous)."""

    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Cible : soit rattachee a un Target, soit URL ad-hoc (CLI).
    target_id: Mapped[int | None] = mapped_column(
        ForeignKey("targets.id", ondelete="SET NULL"), index=True, nullable=True
    )
    region_id: Mapped[int | None] = mapped_column(
        ForeignKey("regions.id", ondelete="SET NULL"), index=True, nullable=True
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)

    status: Mapped[RunStatus] = mapped_column(
        Enum(RunStatus), default=RunStatus.queued, index=True
    )
    browser: Mapped[str] = mapped_column(String(32), default="chromium")

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Resultat HTTP / erreur eventuelle
    http_status: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)

    # --- Metriques de performance ---
    ttfb_ms: Mapped[float | None] = mapped_column(Float)
    fcp_ms: Mapped[float | None] = mapped_column(Float)          # First Contentful Paint
    lcp_ms: Mapped[float | None] = mapped_column(Float)          # Largest Contentful Paint
    cls: Mapped[float | None] = mapped_column(Float)             # Cumulative Layout Shift
    inp_ms: Mapped[float | None] = mapped_column(Float)          # Interaction to Next Paint
    dom_content_loaded_ms: Mapped[float | None] = mapped_column(Float)
    load_ms: Mapped[float | None] = mapped_column(Float)
    transfer_bytes: Mapped[int | None] = mapped_column(Integer)
    requests_count: Mapped[int | None] = mapped_column(Integer)
    samples: Mapped[int] = mapped_column(Integer, default=1)

    # --- Diagnostics ---
    console_errors: Mapped[list | None] = mapped_column(JSON)
    outbound_ip: Mapped[str | None] = mapped_column(String(64))
    screenshot_path: Mapped[str | None] = mapped_column(String(1024))

    target: Mapped["Target | None"] = relationship(back_populates="runs")
    region: Mapped["Region | None"] = relationship(back_populates="runs")


class Audit(Base, TimestampMixin):
    """Resultat d'audit complet persiste (perf + SEO + a11y) pour l'historique."""

    __tablename__ = "audits"

    id: Mapped[int] = mapped_column(primary_key=True)
    target_id: Mapped[int | None] = mapped_column(
        ForeignKey("targets.id", ondelete="SET NULL"), index=True, nullable=True
    )
    run_id: Mapped[int | None] = mapped_column(
        ForeignKey("runs.id", ondelete="SET NULL"), nullable=True
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    ok: Mapped[bool] = mapped_column(default=False)

    perf_score: Mapped[int | None] = mapped_column(Integer)
    seo_score: Mapped[int | None] = mapped_column(Integer)
    a11y_violations: Mapped[int | None] = mapped_column(Integer)
    broken_links: Mapped[int | None] = mapped_column(Integer)
    issues_count: Mapped[int | None] = mapped_column(Integer)

    # FullAudit serialise (pour le detail dans le dashboard).
    data: Mapped[dict | None] = mapped_column(JSON)


class ScheduleKind(str, enum.Enum):
    audit = "audit"      # perf + SEO + a11y (une page)
    perf = "perf"        # perf seule
    site = "site"        # audit multi-pages


class Schedule(Base, TimestampMixin):
    """Audit recurrent planifie (intervalle simple en minutes)."""

    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(primary_key=True)
    target_id: Mapped[int | None] = mapped_column(
        ForeignKey("targets.id", ondelete="CASCADE"), index=True, nullable=True
    )
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    kind: Mapped[ScheduleKind] = mapped_column(
        Enum(ScheduleKind), default=ScheduleKind.audit
    )
    interval_minutes: Mapped[int] = mapped_column(Integer, default=1440)  # def: 1/j
    enabled: Mapped[bool] = mapped_column(default=True, index=True)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True
    )
