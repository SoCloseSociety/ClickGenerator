"""Audit de securite DEFENSIF d'un site/serveur autorise.

Red-team au service du blue-team : on mesure la posture de securite (TLS,
en-tetes, cookies, fichiers sensibles exposes, divulgation de version) pour
savoir si la cible est protegee. **Lecture seule**, borne, cibles autorisees.
Aucun exploit, aucun payload offensif, aucune force brute.
"""

from __future__ import annotations

import asyncio
import re
import socket
import ssl
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx
from loguru import logger

from app.schemas import CookieFlags, SecurityFinding, SecurityScanResult

_UA = "ClickGeneratorSecurityScan"

# En-tetes de securite verifies (presence).
_HEADERS = [
    "strict-transport-security",
    "content-security-policy",
    "x-frame-options",
    "x-content-type-options",
    "referrer-policy",
    "permissions-policy",
    "cross-origin-opener-policy",
    "cross-origin-resource-policy",
]

# Fichiers/chemins sensibles dont l'exposition est une fuite (verif defensive).
# Liste FIXE et courte (lecture seule, borne) — on cherche des fuites, pas a exploiter.
_SENSITIVE_PATHS = [
    "/.git/config",
    "/.env",
    "/.svn/entries",
    "/.DS_Store",
    "/server-status",
    "/phpinfo.php",
    "/wp-config.php.bak",
    "/.well-known/security.txt",  # sa PRESENCE est positive
]

_VERSION_RE = re.compile(r"\d+\.\d+")


def _supports_weak_tls(host: str, port: int, timeout: float = 6.0) -> bool:
    """Tente une poignee de main TLS<=1.1 : si elle reussit, c'est une faiblesse."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        ctx.maximum_version = ssl.TLSVersion.TLSv1_1
        ctx.minimum_version = ssl.TLSVersion.TLSv1
    except (ValueError, AttributeError):
        return False
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            with ctx.wrap_socket(sock, server_hostname=host):
                return True  # le serveur a accepte TLS<=1.1
    except Exception:  # noqa: BLE001 — refus = bonne nouvelle
        return False


def _tls_handshake(host: str, port: int, timeout: float = 8.0) -> dict:
    ctx = ssl.create_default_context()
    with socket.create_connection((host, port), timeout=timeout) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as ssock:
            return {"version": ssock.version(), "cert": ssock.getpeercert()}


def _parse_cookies(set_cookie_values: list[str]) -> list[CookieFlags]:
    cookies: list[CookieFlags] = []
    for raw in set_cookie_values:
        low = raw.lower()
        name = raw.split("=", 1)[0].strip()
        same = None
        m = re.search(r"samesite=(\w+)", low)
        if m:
            same = m.group(1)
        cookies.append(CookieFlags(
            name=name[:60],
            secure="secure" in low,
            http_only="httponly" in low,
            same_site=same,
        ))
    return cookies


async def scan_security(url: str) -> SecurityScanResult:
    """Audit de posture de securite (defensif, lecture seule, borne)."""
    parsed = urlparse(url)
    res = SecurityScanResult(url=url)
    findings: list[SecurityFinding] = []

    try:
        async with httpx.AsyncClient(
            http2=True, follow_redirects=True, timeout=20.0,
            headers={"User-Agent": _UA},
        ) as client:
            resp = await client.get(url)
    except Exception as exc:  # noqa: BLE001
        logger.error(f"[security] echec {url}: {exc}")
        res.error = str(exc)
        return res

    res.ok = True
    res.final_url = str(resp.url)
    h = resp.headers

    # --- En-tetes de securite ---
    res.headers_present = {name: name in h for name in _HEADERS}
    for name, present in res.headers_present.items():
        if not present:
            sev = "high" if name in (
                "strict-transport-security", "content-security-policy"
            ) else "medium"
            findings.append(SecurityFinding(
                id=f"missing-{name}", severity=sev,
                message=f"En-tete manquant : {name}",
            ))

    # HSTS detail
    hsts = h.get("strict-transport-security", "")
    if hsts:
        m = re.search(r"max-age=(\d+)", hsts)
        res.hsts_max_age = int(m.group(1)) if m else 0
        res.hsts_preload = "preload" in hsts.lower()
        if res.hsts_max_age < 15552000:  # < 180j
            findings.append(SecurityFinding(
                id="hsts-short", severity="low",
                message="HSTS max-age faible (<180j)",
            ))

    # CSP qualite
    csp = h.get("content-security-policy", "")
    if csp:
        res.csp_unsafe = "unsafe-inline" in csp or "unsafe-eval" in csp
        if res.csp_unsafe:
            findings.append(SecurityFinding(
                id="csp-unsafe", severity="medium",
                message="CSP contient 'unsafe-inline'/'unsafe-eval'",
            ))

    # --- Divulgation de version ---
    res.server_banner = h.get("server")
    res.powered_by = h.get("x-powered-by")
    for label, val in (("Server", res.server_banner), ("X-Powered-By", res.powered_by)):
        if val and _VERSION_RE.search(val):
            findings.append(SecurityFinding(
                id="version-disclosure", severity="low",
                message=f"Divulgation de version via {label}", detail=val,
            ))

    # --- Cookies ---
    res.cookies = _parse_cookies(resp.headers.get_list("set-cookie"))
    for c in res.cookies:
        if not c.secure or not c.http_only:
            findings.append(SecurityFinding(
                id=f"cookie-{c.name}", severity="medium",
                message=f"Cookie '{c.name}' sans Secure/HttpOnly",
            ))

    # --- TLS ---
    if parsed.scheme == "https":
        host, port = parsed.hostname or "", parsed.port or 443
        try:
            tls = await asyncio.to_thread(_tls_handshake, host, port)
            res.tls_version = tls["version"]
            cert = tls["cert"]
            na = cert.get("notAfter")
            if na:
                exp = datetime.strptime(na, "%b %d %H:%M:%S %Y %Z").replace(
                    tzinfo=timezone.utc)
                res.cert_days_left = (exp - datetime.now(timezone.utc)).days
                if res.cert_days_left < 21:
                    findings.append(SecurityFinding(
                        id="cert-expiry", severity="high",
                        message=f"Certificat expire dans {res.cert_days_left}j"))
            for rdn in cert.get("issuer", ()):
                for k, v in rdn:
                    if k == "organizationName":
                        res.cert_issuer = v
        except Exception as exc:  # noqa: BLE001
            findings.append(SecurityFinding(
                id="tls-error", severity="high",
                message="Handshake TLS impossible", detail=str(exc)[:80]))
        res.weak_tls_supported = await asyncio.to_thread(_supports_weak_tls, host, port)
        if res.weak_tls_supported:
            findings.append(SecurityFinding(
                id="weak-tls", severity="high",
                message="Protocoles TLS obsoletes (<=1.1) acceptes"))
    else:
        findings.append(SecurityFinding(
            id="no-https", severity="critical", message="Pas de HTTPS"))

    # --- Fichiers sensibles exposes (lecture seule, borne) ---
    base = f"{parsed.scheme}://{parsed.netloc}"
    await _check_exposed_paths(base, res, findings)

    # --- Score / grade ---
    res.findings = findings
    res.score, res.grade = _grade(findings)
    return res


async def _check_exposed_paths(
    base: str, res: SecurityScanResult, findings: list[SecurityFinding]
) -> None:
    async with httpx.AsyncClient(
        follow_redirects=False, timeout=10.0, headers={"User-Agent": _UA}
    ) as client:
        async def _probe(path: str) -> None:
            try:
                r = await client.get(base + path)
            except Exception:  # noqa: BLE001
                return
            if path == "/.well-known/security.txt":
                res.has_security_txt = r.status_code == 200
                return
            if r.status_code == 200 and len(r.content) > 0:
                res.exposed_paths.append(path)
                findings.append(SecurityFinding(
                    id=f"exposed{path}", severity="critical",
                    message=f"Fichier sensible exposé : {path}"))

        await asyncio.gather(*[_probe(p) for p in _SENSITIVE_PATHS])

    if not res.has_security_txt:
        findings.append(SecurityFinding(
            id="no-security-txt", severity="info",
            message="Pas de /.well-known/security.txt (RFC 9116)"))


_SEV_PENALTY = {"critical": 35, "high": 15, "medium": 7, "low": 3, "info": 0}


def _grade(findings: list[SecurityFinding]) -> tuple[int, str]:
    score = 100 - sum(_SEV_PENALTY.get(f.severity, 0) for f in findings)
    score = max(0, min(100, score))
    grade = ("A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60
             else "D" if score >= 45 else "E" if score >= 30 else "F")
    return score, grade
