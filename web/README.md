# ClickGenerator — Web (Next.js, scaffold)

> ⚠️ **Statut : scaffold / point de départ.** Le dashboard **opérationnel complet**
> est déjà servi par le moteur (`engine/run-dashboard.sh`, 10 onglets). Ce dossier
> est l'amorce de la version **Next.js multi-tenant** (comptes, 150 clients, auth,
> graphes de tendances) — il nécessite `npm install` et n'est pas encore packagé/testé.

## Démarrage

```bash
cd web
npm install
ENGINE_URL=http://127.0.0.1:8200 npm run dev   # -> http://localhost:3000
```

Le front proxy `/api/engine/*` vers le moteur FastAPI (voir `next.config.ts`),
ce qui évite CORS et garde l'URL du moteur côté serveur.

## Reste à faire (Phase 6 full)
- Auth / comptes (NextAuth + Prisma sur le même Postgres que l'engine).
- Vues multi-tenant : clients → projets → cibles, historique d'audits, graphes de tendances (Recharts).
- Déclenchement d'audits/scans/bulk depuis l'UI (les endpoints existent déjà côté engine).
- Multi-utilisateur, rôles, partage de rapports clients.

## Pourquoi un scaffold et pas le produit fini ?
La version multi-tenant avec auth/billing est un chantier à part entière. Le pattern
(`web/` Next.js + `engine/` Python) sépare front et moteur ; l'API du moteur est déjà
entièrement consommable en REST. Cette amorce prouve l'intégration (liste les clients).
