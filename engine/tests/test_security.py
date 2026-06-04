"""Tests sécurité : authz gate, scan défensif, alerting, défense ramp, PDF."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app import authz
from app.alerting import evaluate_audit
from app.models import Audit
from app.ramp import run_ramp_test
from app.security_scan import _grade, scan_security
from app.schemas import SecurityFinding


# --------- Authorization gate ---------

def test_authz_empty_allows(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "auth_allowlist", "")
    assert authz.is_authorized("https://nimporte.com/")


def test_authz_enforces(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "auth_allowlist", "example.com, client2.com")
    assert authz.is_authorized("https://example.com/page")
    assert authz.is_authorized("https://www.example.com/")        # sous-domaine
    assert not authz.is_authorized("https://evil.com/")
    assert not authz.is_authorized("https://example.com.evil.com/")


# --------- Grade sécurité ---------

def test_grade_thresholds():
    assert _grade([])[1] == "A"
    crit = [SecurityFinding(id="x", severity="critical", message="m")]
    score, grade = _grade(crit * 2)   # 2 x -35 = 30
    assert grade in ("E", "F")


# --------- Alerting ---------

def test_evaluate_audit():
    good = Audit(url="x", ok=True, perf_score=95, seo_score=92,
                 a11y_violations=0, broken_links=0)
    assert evaluate_audit(good, perf_min=70, seo_min=70, a11y_max=20, broken_max=0) == []
    bad = Audit(url="x", ok=True, perf_score=40, seo_score=50,
                a11y_violations=99, broken_links=3)
    alerts = evaluate_audit(bad, perf_min=70, seo_min=70, a11y_max=20, broken_max=0)
    assert len(alerts) == 4


# --------- Scan sécurité (serveur local) ---------

class _SecHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/.env":                      # fichier sensible exposé
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"SECRET=1")
            return
        if self.path == "/.well-known/security.txt":
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Server", "TestServer/1.2.3")     # divulgation version
        self.end_headers()
        self.wfile.write(b"<html><body>ok</body></html>")

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def sec_server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _SecHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


async def test_scan_security_local(sec_server):
    r = await scan_security(sec_server + "/")
    assert r.ok is True
    assert r.grade in ("A", "B", "C", "D", "E", "F")
    assert "/.env" in r.exposed_paths                          # fuite détectée
    assert any(f.id == "no-https" for f in r.findings)         # http local
    assert any("version" in f.id for f in r.findings)          # Server: x/1.2.3
    assert r.headers_present["x-content-type-options"] is True
    assert r.has_security_txt is False


# --------- Détection de défense sous charge (ramp) ---------

class _BlockHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.send_response(429)                                # rate-limited
        self.end_headers()
        self.wfile.write(b"slow down")

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def blocking_server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _BlockHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


async def test_ramp_detects_defense(blocking_server):
    r = await run_ramp_test(blocking_server + "/", concurrency_steps=[1, 5],
                            requests_per_step=8)
    assert r.defense_detected is True
    assert "429" in (r.defense_signal or "")


# --------- PDF (intégration navigateur) ---------

@pytest.mark.integration
async def test_html_to_pdf(tmp_path):
    from app.report_pdf import html_to_pdf

    out = str(tmp_path / "r.pdf")
    path = await html_to_pdf("<html><body><h1>Test</h1></body></html>", out)
    data = open(path, "rb").read()
    assert data[:4] == b"%PDF"
