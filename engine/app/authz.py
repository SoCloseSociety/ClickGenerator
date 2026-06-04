"""Garde-fou d'autorisation : n'autoriser que les cibles sous mandat.

Pour les operations intrusives (scan securite, charge, ramp, scan serveur),
on verifie que l'hote est dans la liste blanche. Vide = pas d'enforcement
(usage agence/dev) ; renseignee = SEULS ces domaines (et sous-domaines) passent.
C'est le garde-fou recommande par la revue de surete : pas de scan hors mandat.
"""

from __future__ import annotations

from urllib.parse import urlparse

from app.config import settings


def _allowlist() -> list[str]:
    return [d.strip().lower() for d in settings.auth_allowlist.split(",") if d.strip()]


def is_authorized(url: str) -> bool:
    """True si l'hote de `url` est autorise (ou si l'allowlist est vide)."""
    allow = _allowlist()
    if not allow:
        return True  # mode dev/agence : pas d'enforcement
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return False
    return any(host == d or host.endswith("." + d) for d in allow)


def authorization_reason(url: str) -> str:
    return (
        f"Hôte non autorisé : {urlparse(url).hostname}. "
        f"Ajoutez-le à AUTH_ALLOWLIST pour lancer une opération intrusive."
    )
