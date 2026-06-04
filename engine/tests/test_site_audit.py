"""Tests de la decouverte de pages (filtrage des assets)."""

from app.site_audit import _looks_like_page


def test_keeps_html_pages():
    assert _looks_like_page("https://x.fr/")
    assert _looks_like_page("https://x.fr/fr/")
    assert _looks_like_page("https://x.fr/a-propos")
    assert _looks_like_page("https://x.fr/blog/article.html")


def test_drops_assets():
    for asset in [
        "https://x.fr/assets/vendor-CmC8.js",
        "https://x.fr/styles.css",
        "https://x.fr/images/favicon.png",
        "https://x.fr/site.webmanifest",
        "https://x.fr/sitemap.xml",
        "https://x.fr/doc.pdf",
    ]:
        assert not _looks_like_page(asset), asset
