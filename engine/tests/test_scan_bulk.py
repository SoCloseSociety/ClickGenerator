"""Tests scan serveur + bulk contre un serveur HTTP local."""

from __future__ import annotations

import gzip
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.bulk import run_bulk
from app.schemas import ServerScanResult
from app.server_scan import _score, scan_server

_BODY = gzip.compress(b"<html><head><title>x</title></head><body>ok</body></html>")


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        self.wfile.write(_BODY)

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_score_penalizes_missing():
    # Pas de HTTPS + aucun en-tete securite + non compresse -> score bas.
    r = ServerScanResult(
        url="http://x", ok=True, http_version="HTTP/1.1",
        compressed=False, security_headers={"strict-transport-security": False},
    )
    score, issues = _score(r)
    assert score < 70
    assert any("HTTPS" in i for i in issues)


def test_score_rewards_good():
    r = ServerScanResult(
        url="https://x", ok=True, http_version="HTTP/2", compressed=True,
        response_time_ms=120,
        security_headers={h: True for h in [
            "strict-transport-security", "content-security-policy",
            "x-frame-options", "x-content-type-options",
            "referrer-policy", "permissions-policy"]},
    )
    from app.schemas import TlsInfo
    r.tls = TlsInfo(https=True, valid=True, days_until_expiry=200)
    score, issues = _score(r)
    assert score == 100
    assert issues == []


async def test_scan_server_local(server):
    r = await scan_server(server + "/", samples=2)
    assert r.ok is True
    assert r.status == 200
    assert r.compressed is True               # on a mis Content-Encoding: gzip
    assert r.security_headers["x-content-type-options"] is True
    assert r.security_headers["content-security-policy"] is False
    assert r.response_time_ms is not None
    assert r.tls.https is False               # http local -> pas de TLS
    assert 0 <= r.score <= 100


async def test_scan_server_bad_host():
    r = await scan_server("http://nonexistent.invalid.localhost.xyz/")
    assert r.ok is False
    assert r.error is not None


async def test_bulk_server_kind(server):
    res = await run_bulk(urls=[server + "/", server + "/page"], kind="server",
                         concurrency=2)
    assert res.total == 2
    assert res.ok == 2
    assert res.avg_score is not None


async def test_bulk_dedups_urls(server):
    res = await run_bulk(urls=[server + "/", server + "/"], kind="server")
    assert res.total == 1                     # doublon supprime
