"""Tests du test de charge progressif (ramp) : détection genou + run local."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.ramp import _detect_knee, _requests_for, run_ramp_test
from app.schemas import RampStep


def _step(c, p95, succ=1.0):
    return RampStep(concurrency=c, requests=c, throughput_rps=1.0,
                    success_rate=succ, latency_p95_ms=p95)


def test_requests_for():
    assert _requests_for(10, 0) == 40       # auto = 4x
    assert _requests_for(10, 99) == 99      # explicite
    assert _requests_for(1, 0) == 20        # plancher
    assert _requests_for(500, 0) == 400     # plafond


def test_detect_knee_on_latency_explosion():
    steps = [_step(1, 100), _step(5, 120), _step(10, 400)]  # x4 au 3e
    assert _detect_knee(steps, baseline_p95=100) == 10


def test_detect_knee_on_error_rate():
    steps = [_step(1, 100), _step(5, 110, succ=0.90)]       # succès chute
    assert _detect_knee(steps, baseline_p95=100) == 5


def test_no_knee_when_stable():
    steps = [_step(1, 100), _step(5, 120), _step(10, 150)]
    assert _detect_knee(steps, baseline_p95=100) is None


# --- run réel contre un serveur local ---

class _H(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


async def test_run_ramp_local(server):
    r = await run_ramp_test(server + "/", concurrency_steps=[1, 5, 10],
                            requests_per_step=10)
    assert len(r.steps) == 3
    assert [s.concurrency for s in r.steps] == [1, 5, 10]
    assert r.steps[0].degradation_x == 1.0      # baseline
    assert r.max_throughput_rps is not None
    assert r.verdict


async def test_ramp_caps_steps(server):
    # plus de MAX_STEPS paliers demandés -> tronqué
    r = await run_ramp_test(server + "/",
                            concurrency_steps=list(range(1, 30)),
                            requests_per_step=5)
    assert len(r.steps) <= 10
