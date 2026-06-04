"""Analyse SEO on-page a partir du HTML rendu (pur, sans navigateur)."""

from __future__ import annotations

import extruct

from app.schemas import MetaInfo, StructuredData


def _flatten_jsonld_types(data: list) -> list[str]:
    """Extrait tous les @type des blocs JSON-LD (str ou liste)."""
    types: list[str] = []
    for block in data:
        t = block.get("@type")
        if isinstance(t, str):
            types.append(t)
        elif isinstance(t, list):
            types.extend(x for x in t if isinstance(x, str))
        # @graph imbrique
        for node in block.get("@graph", []) or []:
            nt = node.get("@type") if isinstance(node, dict) else None
            if isinstance(nt, str):
                types.append(nt)
            elif isinstance(nt, list):
                types.extend(x for x in nt if isinstance(x, str))
    return sorted(set(types))


def extract_structured_data(html: str, base_url: str) -> StructuredData:
    """Structured data via extruct : JSON-LD, microdata, RDFa, OpenGraph."""
    try:
        data = extruct.extract(
            html,
            base_url=base_url,
            syntaxes=["json-ld", "microdata", "rdfa", "opengraph"],
            uniform=True,
        )
    except Exception:  # noqa: BLE001 — HTML casse ne doit pas planter l'audit
        return StructuredData()

    formats = [k for k, v in data.items() if v]
    og: dict = {}
    twitter: dict = {}
    # En mode uniform=True, chaque bloc opengraph est un dict plat
    # {"og:title": "...", "twitter:card": "...", "@type": ...}.
    for item in data.get("opengraph", []) or []:
        if not isinstance(item, dict):
            continue
        for prop, val in item.items():
            if not isinstance(prop, str):
                continue
            if prop.startswith("og:"):
                og[prop] = val
            elif prop.startswith("twitter:"):
                twitter[prop] = val

    return StructuredData(
        formats_present=formats,
        json_ld_types=_flatten_jsonld_types(data.get("json-ld", []) or []),
        open_graph=og,
        twitter=twitter,
    )


def analyze_meta(dom: dict) -> MetaInfo:
    """Construit MetaInfo a partir d'un dict extrait du DOM (cote navigateur)."""
    title = (dom.get("title") or "").strip() or None
    desc = (dom.get("metaDescription") or "").strip() or None
    return MetaInfo(
        title=title,
        title_length=len(title) if title else 0,
        meta_description=desc,
        description_length=len(desc) if desc else 0,
        canonical=dom.get("canonical") or None,
        meta_robots=dom.get("metaRobots") or None,
        viewport=dom.get("viewport") or None,
        lang=dom.get("lang") or None,
        h1_count=dom.get("h1Count") or 0,
        h1_text=(dom.get("h1Text") or "").strip() or None,
        images_total=dom.get("imagesTotal") or 0,
        images_without_alt=dom.get("imagesWithoutAlt") or 0,
    )


def find_seo_issues(meta: MetaInfo, sd: StructuredData, hreflang: list[str]) -> list[str]:
    """Regles SEO on-page -> liste de problemes lisibles."""
    issues: list[str] = []
    if not meta.title:
        issues.append("Title manquant")
    elif not (10 <= meta.title_length <= 65):
        issues.append(f"Title hors plage recommandee (10-65) : {meta.title_length} car.")
    if not meta.meta_description:
        issues.append("Meta description manquante")
    elif not (50 <= meta.description_length <= 160):
        issues.append(
            f"Meta description hors plage (50-160) : {meta.description_length} car."
        )
    if not meta.canonical:
        issues.append("Balise canonical absente")
    if meta.h1_count == 0:
        issues.append("Aucun H1")
    elif meta.h1_count > 1:
        issues.append(f"Plusieurs H1 ({meta.h1_count})")
    if not meta.viewport:
        issues.append("Meta viewport absente (mobile)")
    if not meta.lang:
        issues.append("Attribut lang absent sur <html>")
    if meta.images_without_alt > 0:
        issues.append(f"{meta.images_without_alt} image(s) sans attribut alt")
    if "og:title" not in sd.open_graph:
        issues.append("OpenGraph incomplet (og:title manquant)")
    if not sd.json_ld_types:
        issues.append("Aucune donnee structuree JSON-LD")
    if meta.meta_robots and "noindex" in meta.meta_robots.lower():
        issues.append("Page en noindex (non indexable)")
    return issues


def seo_score(meta: MetaInfo, sd: StructuredData, n_issues: int) -> int:
    """Score heuristique SEO on-page 0-100."""
    score = 100
    score -= n_issues * 8
    if not meta.title:
        score -= 15
    if not meta.meta_description:
        score -= 10
    return max(0, min(100, score))
