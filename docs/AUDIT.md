# Audit du moteur ClickGenerator — Phase 1

_Audit réalisé sur le code après durcissement (multi-runs médiane + notation CWV)._

## État quantitatif

- **959 lignes** Python dans `engine/app/` · 27 fonctions · 6 endpoints
- **Tests** : 21/21 verts (16 rapides + 5 intégration navigateur)
- **Lint** : `ruff check` → All checks passed
- **Compilation** : `py_compile` → OK

## Ce qui est solide ✅

| Élément | Détail |
|---|---|
| Runner Playwright | cleanup garanti (try/finally), pas de fuite navigateur |
| Métriques | TTFB, FCP, LCP, CLS, DCL, Load, poids, requêtes, status, console |
| Données stables | multi-passes + **médiane** (`--runs N`), champ `samples` |
| Notation | seuils **Core Web Vitals** officiels + score /100 |
| Persistance | SQLAlchemy async, Run historisé |
| API | FastAPI, 404/422 propres, `/docs` |
| Erreurs | échec gracieux (bad domain, 404, timeout, navigateur inconnu) |

## Limites identifiées (→ phases)

| Manque | Impact | Phase |
|---|---|---|
| Modèle `Region` défini mais **pas orchestré** | pas de comparaison multi-région | **P2** |
| Aucun check **SEO** (meta, canonical, hreflang, structured data, robots/sitemap, liens cassés) | cœur métier agence SEO | **P3** |
| Pas de mesure **INP** ni de lib `web-vitals` (PerformanceObserver brut) | LCP/CLS moins précis que la lib Google | **P3** |
| Pas de scoring **Lighthouse** (notation maison only) | score non « standard industrie » | **P3** |
| Aucun **load testing** (concurrence, p50/p95/p99, throughput) | besoin explicite agence | **P4** |
| Pas de **CRUD clients/projets** (modèles présents, pas d'endpoints) | gestion 150 clients | **P5/P6** |
| Pas de **file de jobs / planification** | tests récurrents 24/7 | **P5** |
| Screenshots **jamais purgés** | disque qui gonfle | P8 |
| Pas de **retry** sur échec transitoire | faux négatifs réseau | P8 |
| `transferSize` = 0 en cross-origin sans `Timing-Allow-Origin` | poids sous-estimé sur ressources tierces | connu (limite navigateur) |

## Verdict

Phase 1 = base saine et testée. Les manques sont **fonctionnels** (phases à venir),
pas des bugs. Priorité de build : **P2 (multi-région) → P3 (SEO/Lighthouse) → P4 (load)**.
