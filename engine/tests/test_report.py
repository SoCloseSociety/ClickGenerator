"""Test du generateur de rapport HTML (pur)."""

from app.report import render_site_report
from app.schemas import (
    FullAudit,
    LinksReport,
    MetaInfo,
    RobotsInfo,
    RunMetrics,
    SeoReport,
    StructuredData,
)
from app.site_audit import SiteAudit, SiteAuditSummary


def _audit() -> FullAudit:
    m = RunMetrics(url="https://x.fr", ok=True, lcp_ms=1800, cls=0.05,
                   ttfb_ms=300, http_status=200)
    seo = SeoReport(
        url="https://x.fr",
        meta=MetaInfo(title="Titre", title_length=5, canonical="https://x.fr",
                      lang="fr", h1_count=1),
        structured_data=StructuredData(json_ld_types=["Article"]),
        robots=RobotsInfo(fetched=True, sitemaps=["https://x.fr/sitemap.xml"]),
        links=LinksReport(total=10, internal=8),
        issues=["Meta description manquante"],
        score=72,
    )
    from app.rating import rate_metrics
    return FullAudit(url="https://x.fr", ok=True, perf=m,
                     perf_rating=rate_metrics(m), seo=seo)


def test_render_site_report():
    site = SiteAudit(
        summary=SiteAuditSummary(
            start_url="https://x.fr", pages_audited=1,
            avg_perf_score=88.0, avg_seo_score=72.0,
            total_a11y_violations=3, total_broken_links=0,
        ),
        pages=[_audit()],
    )
    html = render_site_report(site, generated_at="2026-06-04")
    assert "<!doctype html>" in html
    assert "https://x.fr" in html
    assert "Score perf moyen" in html
    assert "Meta description manquante" in html
    assert "Article" in html
    assert "2026-06-04" in html
