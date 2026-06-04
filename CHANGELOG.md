# Changelog

Toutes les évolutions notables de ce projet sont documentées ici.
Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) ;
versionnage [SemVer](https://semver.org/lang/fr/).

## [Unreleased]
- Dashboard Next.js multi-tenant (en cours, scaffold dans `web/`).

## [0.1.0] — 2026-06-05
### Ajouté
- **Moteur** FastAPI + Playwright + SQLAlchemy async.
- **Performance** : Core Web Vitals via `web-vitals` (LCP/INP/CLS/FCP/TTFB),
  multi-passes médiane, notation CWV /100, screenshots.
- **SEO** : meta/canonical/hreflang, structured data (extruct), robots (protego),
  sitemaps, liens cassés, score on-page.
- **Accessibilité** : axe-core (WCAG 2.x A/AA).
- **Audit site** multi-pages + rapports **HTML** & **PDF**.
- **Load testing** async (p50/p95/p99) + **charge progressive** (asymétrie,
  détection du genou, détection de défense 429/WAF).
- **Scan serveur** (TLS, en-têtes, compression, HTTP/2, redirections).
- **Sécurité défensive** : grade A→F (TLS faible, en-têtes, cookies, fichiers
  exposés, divulgation version) + garde-fou `AUTH_ALLOWLIST`.
- **Multi-région** (proxies), **bulk**, **multi-clients** (CRUD), **scheduler**
  d'audits récurrents, **alerting** sur seuils.
- **Dashboard web** 10 onglets, **Docker**, **CI GitHub Actions**, 78 tests.
- Scaffold **Next.js** multi-tenant.

[Unreleased]: https://github.com/SoCloseSociety/ClickGenerator/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/SoCloseSociety/ClickGenerator/releases/tag/v0.1.0
