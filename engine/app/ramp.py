"""Test de charge PROGRESSIF (ramp) pour reveler l'asymetrie charge -> latence.

On rejoue le meme test sur une URL a des niveaux de concurrence croissants et
on observe la degradation : un systeme sain reste plat puis se degrade
brutalement (asymetrie) au-dela d'un seuil — le "genou". On le detecte.

⚠️ Cibles autorisees uniquement. Paliers bornes par les garde-fous loadtest.
"""

from __future__ import annotations

from loguru import logger

from app.loadtest import run_load_test
from app.schemas import RampResult, RampStep

# Paliers de concurrence par defaut (doux -> soutenu).
DEFAULT_STEPS = [1, 5, 10, 25, 50]
MAX_STEPS = 10
# Seuils de detection du "genou".
KNEE_DEGRADATION_X = 3.0     # p95 x3 vs baseline = rupture asymetrique
KNEE_MIN_SUCCESS = 0.98      # ou taux de succes qui chute


def _requests_for(concurrency: int, requested: int) -> int:
    """Nb de requetes du palier (auto = ~4x la concurrence, borne)."""
    if requested > 0:
        return requested
    return max(20, min(400, concurrency * 4))


def _detect_knee(steps: list[RampStep], baseline_p95: float | None) -> int | None:
    """Premier palier ou la perf casse (latence x3 ou succes < seuil)."""
    for s in steps:
        if s.success_rate < KNEE_MIN_SUCCESS:
            return s.concurrency
        if (baseline_p95 and s.latency_p95_ms
                and s.latency_p95_ms >= baseline_p95 * KNEE_DEGRADATION_X):
            return s.concurrency
    return None


async def run_ramp_test(
    url: str,
    *,
    concurrency_steps: list[int] | None = None,
    requests_per_step: int = 0,
    method: str = "GET",
) -> RampResult:
    """Lance des paliers de charge croissants et analyse la degradation."""
    steps_levels = sorted({c for c in (concurrency_steps or DEFAULT_STEPS) if c >= 1})
    steps_levels = steps_levels[:MAX_STEPS]
    if not steps_levels:
        steps_levels = DEFAULT_STEPS

    logger.info(f"[ramp] {url} paliers={steps_levels}")
    steps: list[RampStep] = []
    baseline_p95: float | None = None
    defense_detected = False
    defense_signal: str | None = None

    for c in steps_levels:
        n = _requests_for(c, requests_per_step)
        lt = await run_load_test(url, concurrency=c, requests=n, method=method)
        # Detection de defense active (rate-limit / WAF) sous charge.
        for code in ("429", "403", "503"):
            if not defense_detected and lt.status_distribution.get(code):
                defense_detected = True
                defense_signal = (
                    f"HTTP {code} observé à {c} requêtes simultanées "
                    f"(rate-limiting / WAF actif)")
        step = RampStep(
            concurrency=c,
            requests=lt.total_requests,
            throughput_rps=lt.throughput_rps,
            success_rate=lt.success_rate,
            latency_p50_ms=lt.latency_p50_ms,
            latency_p95_ms=lt.latency_p95_ms,
            latency_p99_ms=lt.latency_p99_ms,
            latency_mean_ms=lt.latency_mean_ms,
        )
        if baseline_p95 is None and step.latency_p95_ms:
            baseline_p95 = step.latency_p95_ms
        if baseline_p95 and step.latency_p95_ms:
            step.degradation_x = round(step.latency_p95_ms / baseline_p95, 2)
        steps.append(step)

    knee = _detect_knee(steps, baseline_p95)
    p95s = [s.latency_p95_ms for s in steps if s.latency_p95_ms]
    asymmetry = round(max(p95s) / min(p95s), 2) if len(p95s) >= 2 and min(p95s) else None
    max_rps = max((s.throughput_rps for s in steps), default=None)

    if knee is not None:
        verdict = (f"Rupture asymetrique a ~{knee} requetes simultanees "
                   f"(latence/erreurs s'envolent au-dela).")
    elif asymmetry and asymmetry < 1.5:
        verdict = "Degradation lineaire et maitrisee sur la plage testee (pas de genou)."
    else:
        verdict = "Degradation progressive sans rupture nette sur la plage testee."

    if not defense_detected:
        defense_signal = ("Aucune défense active détectée (ni 429/403/503) — "
                          "le serveur encaisse sans rate-limiting visible.")

    return RampResult(
        url=url, method=method, steps=steps,
        baseline_p95_ms=baseline_p95, max_throughput_rps=max_rps,
        knee_concurrency=knee, asymmetry_ratio=asymmetry,
        defense_detected=defense_detected, defense_signal=defense_signal,
        verdict=verdict,
    )
