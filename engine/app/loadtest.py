"""Load testing HTTP async (Phase 4).

Implementation native httpx + asyncio (pas de gevent -> pas de conflit avec
Playwright/asyncio). Calcule p50/p95/p99, throughput, taux d'erreur.

⚠️ Tester uniquement des cibles autorisees, avec des paliers raisonnables.
Des garde-fous (concurrence / nb requetes / duree max) limitent les abus.
"""

from __future__ import annotations

import asyncio
from collections import Counter

import httpx
from loguru import logger

from app.schemas import LoadTestResult

# Garde-fous anti-abus.
MAX_CONCURRENCY = 200
MAX_REQUESTS = 100_000
MAX_DURATION_S = 300

_UA = "ClickGeneratorLoadTest"


def _percentile(sorted_vals: list[float], p: float) -> float | None:
    """Percentile par nearest-rank sur une liste deja triee."""
    if not sorted_vals:
        return None
    k = max(0, min(len(sorted_vals) - 1, int(round(p / 100 * len(sorted_vals) + 0.5)) - 1))
    return sorted_vals[k]


async def run_load_test(
    url: str,
    *,
    concurrency: int = 10,
    requests: int = 100,
    duration_s: int = 0,
    method: str = "GET",
    timeout: float = 30.0,
) -> LoadTestResult:
    """Charge `url` avec un pool de `concurrency` workers concurrents.

    Mode "compte" (requests>0) ou mode "duree" (duration_s>0, prioritaire).
    """
    concurrency = max(1, min(MAX_CONCURRENCY, concurrency))
    requests = max(1, min(MAX_REQUESTS, requests))
    duration_s = max(0, min(MAX_DURATION_S, duration_s))

    latencies: list[float] = []
    statuses: Counter = Counter()
    errors = 0
    loop = asyncio.get_event_loop()
    remaining = requests
    lock = asyncio.Lock()

    logger.info(
        f"[load] {url} c={concurrency} "
        f"{'duree=' + str(duration_s) + 's' if duration_s else 'n=' + str(requests)}"
    )

    async with httpx.AsyncClient(
        timeout=timeout, follow_redirects=True, headers={"User-Agent": _UA}
    ) as client:
        start = loop.time()
        deadline = start + duration_s if duration_s else None

        async def worker() -> None:
            nonlocal remaining, errors
            while True:
                if deadline is not None:
                    if loop.time() >= deadline:
                        break
                else:
                    async with lock:
                        if remaining <= 0:
                            break
                        remaining -= 1
                t0 = loop.time()
                try:
                    resp = await client.request(method, url)
                    latencies.append((loop.time() - t0) * 1000)
                    statuses[resp.status_code] += 1
                except Exception:  # noqa: BLE001
                    errors += 1

        await asyncio.gather(*[worker() for _ in range(concurrency)])
        total_time = loop.time() - start

    total = len(latencies) + errors
    ok = sum(c for s, c in statuses.items() if s < 400)
    srt = sorted(latencies)

    return LoadTestResult(
        url=url,
        method=method,
        concurrency=concurrency,
        total_requests=total,
        successful=ok,
        failed=total - ok,
        errors=errors,
        duration_s=round(total_time, 3),
        throughput_rps=round(total / total_time, 2) if total_time > 0 else 0,
        success_rate=round(ok / total, 4) if total else 0,
        latency_min_ms=round(srt[0], 1) if srt else None,
        latency_p50_ms=round(_percentile(srt, 50), 1) if srt else None,
        latency_p95_ms=round(_percentile(srt, 95), 1) if srt else None,
        latency_p99_ms=round(_percentile(srt, 99), 1) if srt else None,
        latency_max_ms=round(srt[-1], 1) if srt else None,
        latency_mean_ms=round(sum(srt) / len(srt), 1) if srt else None,
        status_distribution={str(k): v for k, v in sorted(statuses.items())},
    )
