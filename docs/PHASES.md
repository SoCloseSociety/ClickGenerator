# Roadmap & état des phases

Légende : ✅ fait & testé · 🟡 partiel · ⏳ à venir

| Phase | Contenu | État |
|---|---|---|
| **0** | Socle : config (.env), DB async SQLAlchemy, modèle (Client/Project/Target/Region/Run) | ✅ |
| **1** | Moteur Playwright mono-URL : CWV via **web-vitals**, TTFB/Load, console, screenshot, multi-passes médiane, notation CWV, CLI + API + tests | ✅ |
| **2** | Multi-région : Region CRUD, proxy per-context, orchestration concurrente, comparaison (IP/LCP/score), CLI `compare` + API | ✅ |
| **3** | Audit SEO (meta, canonical, hreflang, structured data via **extruct**, robots via **protego**, liens cassés) + accessibilité **axe-core** + CLI `audit` + API | ✅ |
| **4** | Load testing async (httpx) : throughput, p50/p95/p99, garde-fous, CLI `loadtest` + API | ✅ |
| **5** | CRUD Clients→Projets→Cibles, persistance des audits (perf+SEO+a11y), **scheduler** d'audits récurrents (boucle asyncio, interval/due/next_run) + API | ✅ |
| **6** | Dashboard web servi par FastAPI (**10 onglets** : audit, site, charge, serveur, **sécurité**, bulk, multi-région, clients, planification, historique) ✅ ; **scaffold Next.js** multi-tenant dans `web/` (amorce, `npm install` requis) 🟡 | 🟡 |
| **7** | Reporting : rapport HTML + **PDF** (Playwright `page.pdf`, endpoint `/site-audit/pdf` + CLI `--pdf`) ✅ ; branding/tendances avancés ⏳ | 🟡 |
| **8** | Industrialisation : retries transitoires, sémaphore navigateurs, purge screenshots, **Dockerfile** (image Playwright), **CI GitHub Actions** (ruff+pytest+playwright), **alerting** seuils (`/alerts`) | ✅ |
| **+** | **Scan serveur** (TLS/cert, en-têtes sécurité, compression, HTTP/2, redirections, temps réponse, score) · **Bulk** (audit/scan/perf en masse sur URLs ou cibles d'un projet/client, concurrence bornée) · endpoint `GET /config` | ✅ |
| **+** | **Charge progressive (asymétrique)** : `/loadtest/ramp` + CLI `ramp` — paliers de concurrence croissants, dégradation p95, **détection du genou** (rupture charge→latence) + score d'asymétrie | ✅ |
| **+** | **Sécurité (défense extrême)** : audit défensif (grade A-F : TLS faible, en-têtes, cookies, fichiers exposés, divulgation version), **détection de défense sous charge** (429/WAF), **garde-fou d'autorisation** (`AUTH_ALLOWLIST`) — voir [SECURITY-TOOLS.md](SECURITY-TOOLS.md) | ✅ |

## Détail de ce qui reste

### Phase 5 — Orchestration (prochaine priorité)
- CRUD `Client`/`Project`/`Target` (modèles déjà présents) + endpoints.
- File de jobs : `arq` ou `Celery` ou worker asyncio maison.
- Planification : tests récurrents (cron-like) ; statut queued/running/done/failed sur `Run`.
- Persistance des résultats SEO/a11y (table dédiée ou colonnes JSON sur `Run`).

### Phase 6 — Dashboard (gros morceau)
- `web/` Next.js : Prisma sur **le même Postgres** que l'engine.
- Vues : liste clients, détail projet, historique runs, graphes tendances (Recharts).
- L'engine expose déjà l'API REST consommable par le front.

### Phase 7 — Reporting (compléter)
- Fait : rapport HTML multi-pages autonome.
- Reste : export **PDF** (`page.pdf()` Playwright sur le HTML), branding par client, comparaison historique, envoi auto.

### Phase 8 — Industrialisation
- Purge auto des screenshots (rétention configurable).
- Retries sur échec transitoire (tenacity).
- Alerting si CWV/score franchit un seuil.
- Dockerfile + workers régionaux + CI (lint+tests).

## Options outillage disponibles (cf. docs/TOOLS.md)
Lighthouse (score lab), CrUX API (terrain), k6/Vegeta/Locust (load lourd),
Crawlee (crawl site entier), muffet (liens), sitespeed.io — intégrables en
subprocess/Docker selon besoin.
