"""Tests de l'agregation multi-passes (mediane), sans navigateur."""

from datetime import datetime, timezone

from app.runner.browser import _aggregate, _median
from app.schemas import RunMetrics


def _sample(lcp, ttfb, ok=True, status=200, errors=None):
    return RunMetrics(
        url="http://x",
        ok=ok,
        http_status=status,
        lcp_ms=lcp,
        ttfb_ms=ttfb,
        console_errors=errors or [],
        samples=1,
    )


def test_median_ignores_none():
    assert _median([10, None, 20, 30]) == 20
    assert _median([None, None]) is None
    assert _median([]) is None


def test_aggregate_takes_median():
    now = datetime.now(timezone.utc)
    samples = [_sample(1000, 100), _sample(3000, 300), _sample(2000, 200)]
    agg = _aggregate("http://x", samples, now)
    assert agg.lcp_ms == 2000
    assert agg.ttfb_ms == 200
    assert agg.samples == 3
    assert agg.ok is True


def test_aggregate_ok_false_if_any_fails():
    now = datetime.now(timezone.utc)
    samples = [_sample(1000, 100), _sample(1000, 100, ok=False, status=500)]
    agg = _aggregate("http://x", samples, now)
    assert agg.ok is False


def test_aggregate_unions_console_errors():
    now = datetime.now(timezone.utc)
    samples = [_sample(1, 1, errors=["a"]), _sample(1, 1, errors=["b", "c"])]
    agg = _aggregate("http://x", samples, now)
    assert sorted(agg.console_errors) == ["a", "b", "c"]


def test_aggregate_empty_is_failure():
    now = datetime.now(timezone.utc)
    agg = _aggregate("http://x", [], now)
    assert agg.ok is False
    assert agg.samples == 0
