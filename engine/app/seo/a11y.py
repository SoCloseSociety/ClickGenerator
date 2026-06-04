"""Accessibilite via axe-core (Deque) injecte dans la page Playwright."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from loguru import logger

from app.schemas import A11yReport, A11yViolation

_AXE_JS = (
    Path(__file__).resolve().parent.parent / "runner" / "vendor" / "axe.min.js"
).read_text(encoding="utf-8")

# On cible WCAG 2.0/2.1/2.2 niveaux A et AA (le standard usuel).
_AXE_RUN = """
async () => {
  const res = await axe.run(document, {
    runOnly: { type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'] }
  });
  return res.violations.map(v => ({
    id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.length
  }));
}
"""


async def run_a11y(page) -> A11yReport:
    """Injecte axe-core et lance l'audit sur la page deja chargee."""
    try:
        await page.add_script_tag(content=_AXE_JS)
        violations = await page.evaluate(_AXE_RUN)
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"[seo] axe-core indisponible: {exc}")
        return A11yReport(available=False)

    by_impact = Counter(v.get("impact") or "unknown" for v in violations)
    total_nodes = sum(v["nodes"] for v in violations)
    # Tri par gravite puis nb de noeuds.
    order = {"critical": 0, "serious": 1, "moderate": 2, "minor": 3}
    top = sorted(
        violations, key=lambda v: (order.get(v.get("impact"), 9), -v["nodes"])
    )[:8]

    return A11yReport(
        available=True,
        violations_total=total_nodes,
        by_impact=dict(by_impact),
        top=[A11yViolation(**v) for v in top],
    )
