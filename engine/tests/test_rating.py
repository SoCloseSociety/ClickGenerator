"""Tests de la notation Core Web Vitals (logique pure)."""

from app.rating import GOOD, NEEDS_IMPROVEMENT, POOR, rate_metrics, rate_value
from app.schemas import RunMetrics


def test_rate_value_thresholds():
    assert rate_value("lcp_ms", 2000) == GOOD
    assert rate_value("lcp_ms", 2500) == GOOD          # borne incluse
    assert rate_value("lcp_ms", 3000) == NEEDS_IMPROVEMENT
    assert rate_value("lcp_ms", 5000) == POOR
    assert rate_value("cls", 0.05) == GOOD
    assert rate_value("cls", 0.2) == NEEDS_IMPROVEMENT
    assert rate_value("cls", 0.5) == POOR


def test_rate_value_none_and_unknown():
    assert rate_value("lcp_ms", None) is None
    assert rate_value("inconnu", 100) is None


def test_rate_metrics_perfect_site():
    m = RunMetrics(url="x", ok=True, lcp_ms=1000, fcp_ms=800, cls=0.0, ttfb_ms=200)
    r = rate_metrics(m)
    assert r["score"] == 100
    assert r["overall"] == GOOD
    assert r["metrics"]["lcp"] == GOOD


def test_rate_metrics_poor_site():
    m = RunMetrics(url="x", ok=True, lcp_ms=6000, fcp_ms=5000, cls=0.6, ttfb_ms=3000)
    r = rate_metrics(m)
    assert r["score"] == 20
    assert r["overall"] == POOR


def test_rate_metrics_partial_data():
    # Seul LCP mesure : le score doit quand meme se calculer.
    m = RunMetrics(url="x", ok=True, lcp_ms=2000)
    r = rate_metrics(m)
    assert r["score"] == 100
    assert r["metrics"]["cls"] is None


def test_rate_metrics_no_data():
    m = RunMetrics(url="x", ok=False)
    r = rate_metrics(m)
    assert r["score"] is None
    assert r["overall"] is None
