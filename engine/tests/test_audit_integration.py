"""Test d'integration de l'audit complet (perf+SEO+a11y) contre serveur local.

Lance un vrai chromium -> @integration.
"""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.audit_service import run_full_audit

_PAGE = b"""<!doctype html><html lang="fr"><head>
<meta charset="utf-8">
<title>Page de test SEO et accessibilite</title>
<meta name="description" content="Description de test assez longue pour depasser le seuil minimal recommande de cinquante caracteres sans difficulte.">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="canonical" href="http://127.0.0.1/page">
<link rel="alternate" hreflang="en" href="http://127.0.0.1/en">
<meta property="og:title" content="Page de test">
<meta property="og:type" content="website">
<script type="application/ld+json">
{"@context":"https://schema.org","@type":"WebPage","name":"Test"}
</script>
</head><body>
<h1>Titre principal</h1>
<img src="data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==">
<a href="http://127.0.0.1:PORT/ok">lien interne</a>
<a href="http://127.0.0.1:PORT/404">lien casse</a>
</body></html>"""

_ROBOTS = b"User-agent: *\nAllow: /\nSitemap: http://127.0.0.1/sitemap.xml\n"


class _Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str = "text/plain") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path == "/404":
            self._send(404, b"no")
        elif self.path == "/robots.txt":
            self._send(200, _ROBOTS)
        elif self.path == "/ok":
            self._send(200, b"ok")
        else:
            port = str(self.server.server_address[1]).encode()
            self._send(200, _PAGE.replace(b"PORT", port), "text/html")

    def do_HEAD(self):  # noqa: N802
        self.send_response(404 if self.path == "/404" else 200)
        self.end_headers()

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.mark.integration
async def test_full_audit(server):
    res = await run_full_audit(server + "/page", max_links=10)
    assert res.ok is True

    # Perf
    assert res.perf.lcp_ms is not None
    assert "score" in res.perf_rating

    # SEO
    s = res.seo
    assert s is not None
    assert s.meta.title and s.meta.title_length > 10
    assert s.meta.canonical is not None
    assert s.meta.lang == "fr"
    assert "WebPage" in s.structured_data.json_ld_types
    assert s.structured_data.open_graph.get("og:title") == "Page de test"
    assert "en" in s.hreflang
    assert s.meta.images_without_alt >= 1            # l'img n'a pas d'alt
    assert s.robots.fetched is True
    assert any("sitemap.xml" in sm for sm in s.robots.sitemaps)
    assert any(b["status"] == 404 for b in s.links.broken)  # le lien casse
    assert isinstance(s.score, int)

    # a11y : l'image sans alt doit produire une violation axe
    assert res.a11y is not None and res.a11y.available
    assert res.a11y.violations_total >= 1
