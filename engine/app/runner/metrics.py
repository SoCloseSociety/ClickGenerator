"""Collecte des Core Web Vitals via la lib officielle Google `web-vitals`.

On injecte la lib (build attribution) AVANT navigation, on enregistre des
handlers qui stockent les valeurs sur `window.__cwv`, puis on lit apres
stabilisation. `web-vitals` calcule LCP/INP/CLS/FCP/TTFB exactement comme
Chrome/CrUX (replay des entries `buffered`, suivi du vrai element LCP,
fenetres de session CLS) — bien plus precis qu'un PerformanceObserver maison.
"""

from __future__ import annotations

from pathlib import Path

_VENDOR = Path(__file__).resolve().parent / "vendor"
_WEB_VITALS_JS = (_VENDOR / "web-vitals.iife.js").read_text(encoding="utf-8")

# Lib web-vitals + enregistrement des handlers (reportAllChanges pour le mode lab).
INIT_WEB_VITALS = (
    _WEB_VITALS_JS
    + r"""
;(function () {
  window.__cwv = {};
  var save = function (m) { window.__cwv[m.name] = m.value; };
  try {
    webVitals.onLCP(save, { reportAllChanges: true });
    webVitals.onCLS(save, { reportAllChanges: true });
    webVitals.onINP(save, { reportAllChanges: true });
    webVitals.onFCP(save);
    webVitals.onTTFB(save);
  } catch (e) { window.__cwv.__error = String(e); }
})();
"""
)

# Lit web-vitals + le reste (DCL, load, poids, requetes) via Navigation Timing.
COLLECT_METRICS = r"""
(() => {
  const nav = performance.getEntriesByType('navigation')[0] || {};
  const resources = performance.getEntriesByType('resource') || [];
  let transfer = nav.transferSize || 0;
  for (const r of resources) transfer += (r.transferSize || 0);
  const cwv = window.__cwv || {};
  return {
    ttfb_ms: (cwv.TTFB != null ? cwv.TTFB : (nav.responseStart || null)),
    fcp_ms: (cwv.FCP != null ? cwv.FCP : null),
    lcp_ms: (cwv.LCP != null ? cwv.LCP : null),
    cls: (cwv.CLS != null ? cwv.CLS : 0),
    inp_ms: (cwv.INP != null ? cwv.INP : null),
    dom_content_loaded_ms: nav.domContentLoadedEventEnd || null,
    load_ms: nav.loadEventEnd || null,
    transfer_bytes: transfer || null,
    requests_count: resources.length + 1,
  };
})();
"""
