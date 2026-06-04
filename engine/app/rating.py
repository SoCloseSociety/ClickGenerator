"""Notation des metriques selon les seuils Core Web Vitals (Google).

Donne un verdict good / needs-improvement / poor par metrique + un score global,
pour transformer des chiffres bruts en information actionnable pour le client.

Seuils (mobile/lab) :
  https://web.dev/articles/defining-core-web-vitals-thresholds
"""

from __future__ import annotations

from app.schemas import RunMetrics

GOOD = "good"
NEEDS_IMPROVEMENT = "needs-improvement"
POOR = "poor"

# (metric_key, good_max, ni_max)
_THRESHOLDS: dict[str, tuple[float, float]] = {
    "lcp_ms": (2500, 4000),
    "inp_ms": (200, 500),
    "fcp_ms": (1800, 3000),
    "cls": (0.1, 0.25),
    "ttfb_ms": (800, 1800),
}

# Poids pour le score global (LCP, INP et CLS sont les Core Web Vitals majeurs).
_WEIGHTS = {"lcp_ms": 0.35, "inp_ms": 0.15, "cls": 0.25, "fcp_ms": 0.1, "ttfb_ms": 0.15}
_RATING_SCORE = {GOOD: 100, NEEDS_IMPROVEMENT: 60, POOR: 20}


def rate_value(metric: str, value: float | None) -> str | None:
    """Note une valeur unique. None si non mesuree ou metrique inconnue."""
    if value is None or metric not in _THRESHOLDS:
        return None
    good_max, ni_max = _THRESHOLDS[metric]
    if value <= good_max:
        return GOOD
    if value <= ni_max:
        return NEEDS_IMPROVEMENT
    return POOR


def rate_metrics(m: RunMetrics) -> dict:
    """Note un RunMetrics complet. Retourne par-metrique + score global 0-100."""
    ratings = {
        "lcp": rate_value("lcp_ms", m.lcp_ms),
        "inp": rate_value("inp_ms", m.inp_ms),
        "fcp": rate_value("fcp_ms", m.fcp_ms),
        "cls": rate_value("cls", m.cls),
        "ttfb": rate_value("ttfb_ms", m.ttfb_ms),
    }

    total_weight = 0.0
    weighted = 0.0
    for metric_key, weight in _WEIGHTS.items():
        rating = rate_value(metric_key, getattr(m, metric_key))
        if rating is not None:
            weighted += _RATING_SCORE[rating] * weight
            total_weight += weight

    score = round(weighted / total_weight) if total_weight else None

    if score is None:
        overall = None
    elif score >= 90:
        overall = GOOD
    elif score >= 50:
        overall = NEEDS_IMPROVEMENT
    else:
        overall = POOR

    return {"score": score, "overall": overall, "metrics": ratings}
