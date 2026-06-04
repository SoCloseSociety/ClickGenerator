"""Generateur de rapport HTML autonome a partir d'un SiteAudit (Phase 7 seed).

HTML self-contained (CSS inline) -> ouvrable au navigateur, imprimable en PDF.
"""

from __future__ import annotations

import html

from app.schemas import FullAudit
from app.site_audit import SiteAudit

_COLORS = {"good": "#0cce6b", "needs-improvement": "#ffa400", "poor": "#ff4e42"}


def _score_badge(score: int | None) -> str:
    if score is None:
        return '<span class="badge na">—</span>'
    color = "#0cce6b" if score >= 90 else "#ffa400" if score >= 50 else "#ff4e42"
    return f'<span class="badge" style="background:{color}">{score}</span>'


def _metric_cell(label: str, value, rating: str | None, unit: str = "ms") -> str:
    color = _COLORS.get(rating, "#888")
    val = "—" if value is None else (f"{value:.0f}{unit}" if unit else f"{value:.3f}")
    return (
        f'<div class="metric"><div class="mlabel">{label}</div>'
        f'<div class="mval" style="color:{color}">{val}</div></div>'
    )


def _page_section(p: FullAudit) -> str:
    m, r = p.perf, p.perf_rating
    rm = r.get("metrics", {})
    perf = "".join([
        _metric_cell("LCP", m.lcp_ms, rm.get("lcp")),
        _metric_cell("INP", m.inp_ms, rm.get("inp")),
        _metric_cell("CLS", m.cls, rm.get("cls"), unit=""),
        _metric_cell("TTFB", m.ttfb_ms, rm.get("ttfb")),
    ])

    seo_block = ""
    if p.seo:
        s = p.seo
        issues = "".join(f"<li>{html.escape(i)}</li>" for i in s.issues) or "<li>Aucun problème ✅</li>"
        sd = ", ".join(s.structured_data.json_ld_types) or "aucune"
        seo_block = f"""
        <div class="sub">
          <h4>SEO — score {_score_badge(s.score)}</h4>
          <table>
            <tr><td>Title</td><td>{html.escape(s.meta.title or '—')} ({s.meta.title_length}c)</td></tr>
            <tr><td>Description</td><td>{s.meta.description_length}c</td></tr>
            <tr><td>Canonical</td><td>{'oui' if s.meta.canonical else 'NON'}</td></tr>
            <tr><td>H1 / lang</td><td>{s.meta.h1_count} / {s.meta.lang or '—'}</td></tr>
            <tr><td>Données structurées</td><td>{html.escape(sd)}</td></tr>
            <tr><td>OpenGraph</td><td>{len(s.structured_data.open_graph)} balises</td></tr>
            <tr><td>hreflang</td><td>{len(s.hreflang)}</td></tr>
            <tr><td>robots.txt / sitemaps</td><td>{'trouvé' if s.robots.fetched else 'absent'} / {len(s.robots.sitemaps)}</td></tr>
            <tr><td>Liens (cassés)</td><td>{s.links.total} ({len(s.links.broken)})</td></tr>
          </table>
          <p><strong>Problèmes SEO :</strong></p><ul>{issues}</ul>
        </div>"""

    a11y_block = ""
    if p.a11y and p.a11y.available:
        a = p.a11y
        impacts = ", ".join(f"{k}: {v}" for k, v in a.by_impact.items()) or "aucune"
        tops = "".join(
            f"<li>[{v.impact}] {html.escape(v.id)} ({v.nodes}) — {html.escape(v.help)}</li>"
            for v in a.top
        ) or "<li>Aucune violation ✅</li>"
        a11y_block = f"""
        <div class="sub">
          <h4>Accessibilité (axe-core / WCAG)</h4>
          <p>{a.violations_total} nœud(s) en violation — {impacts}</p>
          <ul>{tops}</ul>
        </div>"""

    status = "✅" if p.ok else "❌"
    return f"""
    <section class="page">
      <h3>{status} {html.escape(p.url)} — perf {_score_badge(r.get('score'))}</h3>
      <div class="metrics">{perf}</div>
      {seo_block}
      {a11y_block}
    </section>"""


def render_site_report(audit: SiteAudit, *, generated_at: str = "") -> str:
    s = audit.summary
    pages_html = "".join(_page_section(p) for p in audit.pages)
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<title>Rapport ClickGenerator — {html.escape(s.start_url)}</title>
<style>
  body{{font-family:-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f5f6f8;color:#1a1a2e}}
  header{{background:#12123a;color:#fff;padding:28px 40px}}
  header h1{{margin:0;font-size:22px}} header p{{margin:6px 0 0;opacity:.8;font-size:13px}}
  .summary{{display:flex;gap:18px;padding:24px 40px;flex-wrap:wrap}}
  .card{{background:#fff;border-radius:12px;padding:18px 22px;box-shadow:0 1px 4px rgba(0,0,0,.08);min-width:150px}}
  .card .big{{font-size:30px;font-weight:700}} .card .lbl{{font-size:12px;color:#666;text-transform:uppercase}}
  main{{padding:0 40px 60px}}
  .page{{background:#fff;border-radius:12px;padding:22px;margin:18px 0;box-shadow:0 1px 4px rgba(0,0,0,.06)}}
  .page h3{{font-size:15px;border-bottom:1px solid #eee;padding-bottom:10px;word-break:break-all}}
  .metrics{{display:flex;gap:24px;margin:14px 0}}
  .metric{{text-align:center}} .mlabel{{font-size:11px;color:#888}} .mval{{font-size:24px;font-weight:700}}
  .sub{{margin-top:14px;border-top:1px dashed #eee;padding-top:12px}}
  .sub h4{{margin:0 0 8px;font-size:14px}}
  table{{border-collapse:collapse;font-size:13px;width:100%;max-width:560px}}
  td{{padding:3px 8px;border-bottom:1px solid #f0f0f0}} td:first-child{{color:#666;width:180px}}
  ul{{font-size:13px;margin:6px 0;padding-left:20px}}
  .badge{{display:inline-block;background:#888;color:#fff;border-radius:6px;padding:1px 9px;font-weight:700;font-size:13px}}
  .badge.na{{background:#ccc}}
</style></head><body>
<header>
  <h1>Rapport d'audit — {html.escape(s.start_url)}</h1>
  <p>ClickGenerator · {s.pages_audited} page(s) auditée(s){(' · ' + generated_at) if generated_at else ''}</p>
</header>
<div class="summary">
  <div class="card"><div class="lbl">Score perf moyen</div><div class="big">{s.avg_perf_score if s.avg_perf_score is not None else '—'}</div></div>
  <div class="card"><div class="lbl">Score SEO moyen</div><div class="big">{s.avg_seo_score if s.avg_seo_score is not None else '—'}</div></div>
  <div class="card"><div class="lbl">Violations a11y</div><div class="big">{s.total_a11y_violations}</div></div>
  <div class="card"><div class="lbl">Liens cassés</div><div class="big">{s.total_broken_links}</div></div>
</div>
<main>{pages_html}</main>
</body></html>"""
