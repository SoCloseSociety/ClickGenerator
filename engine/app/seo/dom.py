"""Script JS d'extraction des signaux SEO depuis le DOM rendu."""

DOM_EXTRACT = r"""
(() => {
  const q = (sel) => document.querySelector(sel);
  const attr = (sel, a) => { const e = q(sel); return e ? e.getAttribute(a) : null; };

  const h1s = Array.from(document.querySelectorAll('h1'));
  const imgs = Array.from(document.querySelectorAll('img'));
  const hreflang = Array.from(document.querySelectorAll('link[rel="alternate"][hreflang]'))
    .map(l => l.getAttribute('hreflang'));
  const links = Array.from(document.querySelectorAll('a[href]'))
    .map(a => a.href).filter(Boolean);

  return {
    title: document.title || null,
    metaDescription: attr('meta[name="description"]', 'content'),
    canonical: attr('link[rel="canonical"]', 'href'),
    metaRobots: attr('meta[name="robots"]', 'content'),
    viewport: attr('meta[name="viewport"]', 'content'),
    lang: document.documentElement.getAttribute('lang'),
    h1Count: h1s.length,
    h1Text: h1s.length ? h1s[0].textContent : null,
    imagesTotal: imgs.length,
    imagesWithoutAlt: imgs.filter(i => !i.getAttribute('alt')).length,
    hreflang: hreflang,
    links: links,
  };
})();
"""
