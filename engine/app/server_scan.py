"""Scan de performance & securite SERVEUR (couche transport/HTTP, sans navigateur).

Complementaire de l'audit navigateur (CWV) : analyse ce que le serveur renvoie —
TLS/certificat, en-tetes de securite, compression, version HTTP, redirections,
temps de reponse serveur (median sur N echantillons).
"""

from __future__ import annotations

import asyncio
import socket
import ssl
import statistics
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx
from loguru import logger

from app.config import settings
from app.schemas import ServerScanResult, TlsInfo

_UA = "ClickGeneratorServerScan"

# En-tetes de securite recommandes (poids egal).
_SECURITY_HEADERS = [
    "strict-transport-security",
    "content-security-policy",
    "x-frame-options",
    "x-content-type-options",
    "referrer-policy",
    "permissions-policy",
]


def _tls_cert(host: str, port: int = 443, timeout: float = 10.0) -> dict:
    """Recupere le certificat TLS (appel bloquant -> a lancer dans un thread)."""
    ctx = ssl.create_default_context()
    with socket.create_connection((host, port), timeout=timeout) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as ssock:
            return ssock.getpeercert()


async def _get_tls_info(url: str) -> TlsInfo:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        return TlsInfo(https=False)
    host = parsed.hostname or ""
    port = parsed.port or 443
    try:
        cert = await asyncio.to_thread(_tls_cert, host, port)
        not_after = cert.get("notAfter")
        expires = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(
            tzinfo=timezone.utc
        )
        days = (expires - datetime.now(timezone.utc)).days
        issuer = ""
        for rdn in cert.get("issuer", ()):  # tuple de tuples
            for key, val in rdn:
                if key == "organizationName":
                    issuer = val
        return TlsInfo(
            https=True,
            valid=days >= 0,
            issuer=issuer or None,
            days_until_expiry=days,
            expires_at=expires.isoformat(),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"[server-scan] TLS illisible {host}: {exc}")
        return TlsInfo(https=True, valid=False)


async def scan_server(url: str, *, samples: int | None = None) -> ServerScanResult:
    """Analyse la reponse serveur de `url`."""
    samples = samples or settings.server_scan_samples
    headers = {"User-Agent": _UA, "Accept-Encoding": "gzip, deflate, br"}

    try:
        async with httpx.AsyncClient(
            http2=True, follow_redirects=True, timeout=20.0, headers=headers
        ) as client:
            resp = await client.get(url)
            # Echantillons de temps de reponse (median).
            timings = [resp.elapsed.total_seconds() * 1000]
            for _ in range(max(0, samples - 1)):
                r2 = await client.get(url)
                timings.append(r2.elapsed.total_seconds() * 1000)
    except Exception as exc:  # noqa: BLE001
        logger.error(f"[server-scan] echec {url}: {exc}")
        return ServerScanResult(url=url, ok=False, error=str(exc))

    h = resp.headers
    sec = {name: name in h for name in _SECURITY_HEADERS}
    sec_score = round(100 * sum(sec.values()) / len(_SECURITY_HEADERS))
    tls = await _get_tls_info(str(resp.url))
    content_encoding = h.get("content-encoding")
    body_len = len(resp.content)

    result = ServerScanResult(
        url=url,
        final_url=str(resp.url),
        ok=resp.status_code < 400,
        status=resp.status_code,
        http_version=resp.http_version,
        server=h.get("server"),
        powered_by=h.get("x-powered-by"),
        content_encoding=content_encoding,
        compressed=bool(content_encoding),
        response_bytes=int(h.get("content-length") or body_len) or None,
        response_time_ms=round(statistics.median(timings), 1),
        redirects=len(resp.history),
        redirect_chain=[str(r.url) for r in resp.history],
        tls=tls,
        security_headers=sec,
        security_score=sec_score,
    )
    result.score, result.issues = _score(result)
    return result


def _score(r: ServerScanResult) -> tuple[int, list[str]]:
    """Score serveur global 0-100 + problemes lisibles."""
    score = 100
    issues: list[str] = []

    if not r.tls.https:
        score -= 30
        issues.append("Pas de HTTPS")
    elif r.tls.valid is False:
        score -= 25
        issues.append("Certificat TLS invalide")
    elif r.tls.days_until_expiry is not None and r.tls.days_until_expiry < 21:
        score -= 10
        issues.append(f"Certificat TLS expire dans {r.tls.days_until_expiry} j")

    missing = [name for name, present in r.security_headers.items() if not present]
    score -= min(30, len(missing) * 5)
    for m in missing:
        issues.append(f"En-tete de securite manquant : {m}")

    if not r.compressed:
        score -= 10
        issues.append("Reponse non compressee (gzip/br absent)")
    if r.http_version and "2" not in r.http_version and "3" not in r.http_version:
        score -= 5
        issues.append(f"HTTP/1.x ({r.http_version}) — HTTP/2+ recommande")
    if r.response_time_ms and r.response_time_ms > 1000:
        score -= 10
        issues.append(f"Temps de reponse serveur eleve ({r.response_time_ms:.0f} ms)")

    return max(0, min(100, score)), issues
