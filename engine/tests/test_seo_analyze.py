"""Tests SEO purs (sans navigateur) : extruct, meta, issues, score, liens."""

from app.seo.analyze import (
    analyze_meta,
    extract_structured_data,
    find_seo_issues,
    seo_score,
)
from app.seo.links import classify_links

_HTML = """<!doctype html><html lang="fr"><head>
<title>Ma super page de test</title>
<meta name="description" content="Une description suffisamment longue pour passer le seuil minimal de cinquante caracteres facilement.">
<link rel="canonical" href="https://exemple.fr/page">
<meta property="og:title" content="Ma super page">
<meta property="og:type" content="website">
<script type="application/ld+json">
{"@context":"https://schema.org","@type":"Article","headline":"Hello"}
</script>
</head><body><h1>Titre principal</h1></body></html>"""


def test_extract_structured_data():
    sd = extract_structured_data(_HTML, "https://exemple.fr/page")
    assert "Article" in sd.json_ld_types
    assert sd.open_graph.get("og:title") == "Ma super page"
    assert "json-ld" in sd.formats_present


def test_analyze_meta_from_dom():
    dom = {
        "title": "Ma super page de test",
        "metaDescription": "x" * 120,
        "canonical": "https://exemple.fr/page",
        "lang": "fr",
        "viewport": "width=device-width",
        "h1Count": 1,
        "h1Text": "Titre",
        "imagesTotal": 3,
        "imagesWithoutAlt": 1,
    }
    meta = analyze_meta(dom)
    assert meta.title_length == len("Ma super page de test")
    assert meta.description_length == 120
    assert meta.images_without_alt == 1


def test_find_issues_clean_page():
    dom = {
        "title": "Un titre correct pour le SEO",
        "metaDescription": "d" * 120, "canonical": "https://x.fr",
        "lang": "fr", "viewport": "width=device-width",
        "h1Count": 1, "imagesTotal": 2, "imagesWithoutAlt": 0,
    }
    meta = analyze_meta(dom)
    sd = extract_structured_data(_HTML, "https://x.fr")
    issues = find_seo_issues(meta, sd, ["fr", "en"])
    assert issues == []  # page propre -> aucun probleme


def test_find_issues_bad_page():
    meta = analyze_meta({"h1Count": 0, "imagesTotal": 5, "imagesWithoutAlt": 5})
    sd = extract_structured_data("<html></html>", "https://x.fr")
    issues = find_seo_issues(meta, sd, [])
    joined = " ".join(issues)
    assert "Title manquant" in joined
    assert "canonical" in joined.lower()
    assert "Aucun H1" in joined
    assert seo_score(meta, sd, len(issues)) < 50


def test_classify_links():
    internal, external = classify_links(
        "https://site.fr/page",
        ["https://site.fr/a", "https://autre.com/b", "mailto:x@y.fr",
         "https://site.fr/a"],  # doublon
    )
    assert internal == ["https://site.fr/a"]
    assert external == ["https://autre.com/b"]
