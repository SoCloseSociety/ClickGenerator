# Outils open-source — analyse & exécution haute précision

Recherche GitHub (juin 2026) des meilleures libs OSS pour notre stack
**Python + FastAPI + Playwright**. ⭐ = ordre de grandeur des stars. ⚠️ = licence à surveiller.
✅ = retenu / intégré dans ClickGenerator.

## A. Performance & Core Web Vitals

| Outil | Ce que ça fait | Repo | Licence | Statut |
|---|---|---|---|---|
| ✅ **web-vitals** (Google) | CWV exacts (LCP/INP/CLS/FCP/TTFB) comme Chrome/CrUX, lib JS ~2KB, build *attribution* | github.com/GoogleChrome/web-vitals ⭐8.5k | Apache-2.0 | très actif |
| **Lighthouse** | Score perf 0-100 « standard », TBT, Speed Index, throttling | github.com/GoogleChrome/lighthouse ⭐30k | Apache-2.0 | très actif |
| **Playwright CDP** `Performance.getMetrics` | heap, listeners, timing bruts (diagnostic, pas de CWV) | microsoft/playwright | Apache-2.0 | actif |
| **CrUX API** | données **vrais utilisateurs** (p75) que Google classe | developer.chrome.com/docs/crux | (API Google) | actif |
| sitespeed.io / Browsertime | suite perf complète + waterfall/vidéo (Docker) | github.com/sitespeedio | MIT/Apache | actif |

> ❌ Écartés : **perfume.js** (dormant 2024, simple wrapper de web-vitals), **WebPageTest** self-host (⚠️ licence Polyform non-OSI + lourd).
> **Nuance clé** : CLS/INP ne sont finaux qu'au `visibilitychange` → il faut « flusher » la page cachée avant de lire, sinon sous-estimation. (C'est l'erreur n°1 des moteurs maison — corrigée chez nous en P3.)

## B. Load testing & multi-région

| Outil | Couche | Intégration Python | Repo | Licence |
|---|---|---|---|---|
| ✅ **Locust** | HTTP (+ browser via task) | **lib native** (`from locust.env import Environment`) | github.com/locustio/locust ⭐28k | MIT |
| **k6** (Grafana) | HTTP **+ browser CDP** | subprocess + JSON (`--summary-trend-stats`) | github.com/grafana/k6 ⭐31k | ⚠️ AGPL-3.0 |
| **Vegeta** | HTTP débit constant (tail-latency honnête) | subprocess + JSON | github.com/tsenart/vegeta ⭐25k | MIT |
| **hey** | smoke HTTP simple | subprocess + CSV | github.com/rakyll/hey ⭐20k | Apache-2.0 |
| ✅ **Playwright per-context proxy** | navigateur / multi-région | **API Python native** (`new_context(proxy=...)`) | playwright | Apache-2.0 |
| **Docker regional runners** (`mcr.microsoft.com/playwright`) | navigateur / scale régional | ton code | MIT/Apache | actif |
| **browserless** | farm Chromium distante (`connect_over_cdp`) | natif | ⭐13k | ⚠️ SSPL (non-OSI) |
| Selenium Grid | grille navigateur | expérimental pour PW | ⭐8.6k | Apache-2.0 |

> ❌ Écartés : **wrk** (stale, sortie regex), **wrk2** (abandonné), **Gatling** (JVM, pas de Python), **Boom** (archivé 2020).
> **Choix d'archi** : Locust monkey-patche via gevent → conflit avec asyncio/Playwright. Notre load-tester P4 est donc **async httpx natif** (p50/p95/p99), Locust/k6/Vegeta restant dispo en option lourde.

## C. SEO, accessibilité & crawl

| Outil | Signal | Repo | Licence |
|---|---|---|---|
| ✅ **axe-core** (Deque) | accessibilité WCAG (contraste, ARIA, alt, labels…) — JS injectable | github.com/dequelabs/axe-core ⭐7k | MPL-2.0 |
| ✅ **extruct** | structured data : **JSON-LD, Microdata, RDFa, OpenGraph** | github.com/scrapinghub/extruct ⭐966 | BSD-3 |
| ✅ **protego** | robots.txt (spec Google) + découverte sitemaps | github.com/scrapy/protego | BSD-3 |
| ✅ **trafilatura** | contenu principal, word count, métadonnées | github.com/adbar/trafilatura ⭐6k | Apache-2.0 |
| **Crawlee-Python** | crawl async, `PlaywrightCrawler` (backbone site entier) | github.com/apify/crawlee-python ⭐9k | Apache-2.0 |
| **advertools** | SEO en DataFrames (hreflang, sitemap_to_df, robotstxt_to_df) | github.com/eliasdabbas/advertools ⭐1.4k | MIT |
| **ultimate-sitemap-parser** | récursion sitemap-index | mediacloud/usp | ⚠️ GPL-3.0 |
| **muffet** | liens cassés ultra-rapide (binaire Go) | github.com/raviqqe/muffet ⭐2.6k | MIT |

> ❌ Écartés : **Greenflare** (stale 2021), **pa11y** (redondant avec axe-core), **axe-selenium** (mauvais driver).

## Stack minimale retenue pour ClickGenerator

- **Perf** : web-vitals (injecté, précis) + notation maison CWV ; Lighthouse/CrUX en option.
- **SEO/a11y** : axe-core (injecté) + extruct (structured data) + protego (robots/sitemap) + checks meta/canonical/hreflang/OG sur le DOM rendu.
- **Multi-région** : Playwright per-context proxy (déjà câblé) ; Docker regional runners pour scaler.
- **Load** : load-tester async httpx natif (p50/p95/p99) ; Locust/k6/Vegeta en option.
