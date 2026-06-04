"""Configuration centralisee (lue depuis .env), via pydantic-settings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Racine du module engine/ (engine/app/config.py -> engine/)
ENGINE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Tous les reglages du moteur. Surchageables via variables d'env / .env."""

    model_config = SettingsConfigDict(
        env_file=str(ENGINE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Base de donnees
    database_url: str = Field(
        default="sqlite+aiosqlite:///./clickgen.sqlite3",
        description="URL SQLAlchemy async (SQLite par defaut, Postgres en prod).",
    )

    # Stockage des artefacts
    storage_dir: Path = Field(default=ENGINE_DIR / "storage")

    # Navigateur
    browser: str = Field(default="chromium", description="chromium | firefox | webkit")
    headless: bool = Field(default=True)
    nav_timeout_ms: int = Field(default=30_000)
    nav_retries: int = Field(default=1, description="Retries sur erreur reseau transitoire")
    max_concurrent_browsers: int = Field(
        default=4, description="Limite de sessions navigateur simultanees"
    )

    # Retention des screenshots (jours, 0 = jamais purger)
    screenshot_retention_days: int = Field(default=14)

    # Planificateur d'audits recurrents
    scheduler_enabled: bool = Field(default=True)

    # Operations en masse (bulk)
    bulk_concurrency: int = Field(default=4, description="Taches bulk simultanees")

    # Scan serveur
    server_scan_samples: int = Field(default=3, description="Echantillons TTFB serveur")

    # Garde-fou d'autorisation : hotes/domaines autorises pour les operations
    # intrusives (scan securite, charge, ramp...). Vide = pas d'enforcement
    # (mode agence/dev) ; renseigne = SEULS ces domaines sont acceptes.
    #   ex: AUTH_ALLOWLIST=client1.com,client2.com
    auth_allowlist: str = Field(default="")

    # Seuils d'alerte (audits)
    alert_perf_min: int = Field(default=70)
    alert_seo_min: int = Field(default=70)
    alert_a11y_max: int = Field(default=20)       # violations a11y tolerees
    alert_broken_links_max: int = Field(default=0)

    # Logs
    log_level: str = Field(default="INFO")

    @property
    def screenshots_dir(self) -> Path:
        return self.storage_dir / "screenshots"


@lru_cache
def get_settings() -> Settings:
    """Instance unique (mise en cache) des reglages."""
    settings = Settings()
    # On garantit que les repertoires existent.
    settings.screenshots_dir.mkdir(parents=True, exist_ok=True)
    return settings


settings = get_settings()
