"""Test d'integration du runner Playwright contre un serveur HTTP local.

Lance un vrai navigateur (chromium) -> marque @integration.
Necessite : playwright install chromium.
"""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.runner import measure_url

_HTML = b"""<!doctype html><html><head><title>Test</title></head>
<body><h1>Bonjour</h1><img src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='400' height='300'%3E%3Crect width='400' height='300' fill='%23ccc'/%3E%3C/svg%3E" width="400" height="300"/>
<p>Contenu de test pour mesurer LCP.</p></body></html>"""


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path == "/404":
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"nope")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(_HTML)

    def log_message(self, *args):  # silence
        pass


@pytest.fixture(scope="module")
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    httpd.shutdown()


@pytest.mark.integration
async def test_measure_ok(server):
    m = await measure_url(server + "/", screenshot=False, repeats=1)
    assert m.ok is True
    assert m.http_status == 200
    assert m.lcp_ms is not None and m.lcp_ms > 0
    assert m.load_ms is not None
    assert m.samples == 1


@pytest.mark.integration
async def test_measure_median(server):
    m = await measure_url(server + "/", screenshot=False, repeats=3)
    assert m.ok is True
    assert m.samples == 3


@pytest.mark.integration
async def test_measure_404(server):
    m = await measure_url(server + "/404", screenshot=False)
    assert m.ok is False
    assert m.http_status == 404


@pytest.mark.integration
async def test_measure_bad_domain():
    m = await measure_url("http://nonexistent.invalid.localhost.xyz/", screenshot=False)
    assert m.ok is False
    assert m.error is not None
    assert m.samples == 0


@pytest.mark.integration
async def test_measure_unknown_browser():
    m = await measure_url("http://127.0.0.1/", browser_name="netscape")
    assert m.ok is False
    assert "netscape" in (m.error or "")
