"""Tests Phase 4 : load testing (percentiles purs + run contre serveur local)."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.loadtest import _percentile, run_load_test


def test_percentile_nearest_rank():
    vals = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert _percentile(vals, 50) in (5, 6)
    assert _percentile(vals, 99) == 10
    assert _percentile(vals, 100) == 10
    assert _percentile([], 50) is None
    assert _percentile([42], 95) == 42


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        code = 500 if self.path == "/err" else 200
        self.send_response(code)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


async def test_load_count_mode(server):
    res = await run_load_test(server + "/", concurrency=5, requests=30)
    assert res.total_requests == 30
    assert res.successful == 30
    assert res.success_rate == 1.0
    assert res.latency_p95_ms is not None
    assert res.throughput_rps > 0
    assert res.status_distribution.get("200") == 30


async def test_load_counts_failures(server):
    res = await run_load_test(server + "/err", concurrency=3, requests=12)
    assert res.total_requests == 12
    assert res.failed == 12          # tous en 500
    assert res.status_distribution.get("500") == 12


async def test_guardrails_clamp():
    # concurrence demandee enorme -> bornee a MAX_CONCURRENCY, peu de requetes.
    res = await run_load_test("http://127.0.0.1:9/", concurrency=99999, requests=2)
    assert res.concurrency <= 200
    assert res.errors == 2           # port mort -> erreurs reseau, pas de crash
