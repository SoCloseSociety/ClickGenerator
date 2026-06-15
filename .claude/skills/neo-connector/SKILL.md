---
name: neo-connector
description: Régénère NEO_CONNECTOR.md (manifeste de connexion pour NeoBot) en auditant ce repo.
---

Tu es en train d'auditer CE repo pour produire un manifeste de connexion machine-lisible
destiné à NeoBot (l'agent Neo de SoClose). NeoBot doit pouvoir appeler TOUTES les
fonctionnalités exposées par ce projet sans deviner. Ne rien inventer : tout doit être
prouvé par le code. Si une info est absente, écris "UNKNOWN -- <fichier où elle devrait être>".

Étapes :
1. Détecte le type de projet (Next.js API routes, FastAPI, Express, etc.) et le framework.
   Ce repo : moteur **FastAPI** dans `engine/app` (app dans `engine/app/main.py`,
   routers dans `engine/app/routes/*.py`). Il y a aussi une CLI Typer (`engine/app/cli.py`),
   un autoclicker desktop (`click.py` + `autoclicker/`) et un scaffold Next.js (`web/`)
   -- ces trois-là ne sont PAS l'API HTTP ; documente-les dans une section "Not part of
   the HTTP API" et ne les câble pas comme outils HTTP Neo.
2. Trouve TOUTES les routes/endpoints exposés (HTTP, webhooks, SSE/WebSocket, cron, queues).
   Pour FastAPI : décorateurs `@router.get/post/put/delete/...` dans `engine/app/routes/*.py`
   + les `@app.get/...` dans `engine/app/main.py`. Note le `prefix=` de chaque APIRouter.
3. Pour chaque endpoint, extrait : méthode, chemin complet, auth requise (header/cookie/clé),
   params d'entrée (body/query, types, requis/optionnels -- depuis les schémas Pydantic dans
   `engine/app/schemas.py` ou les BaseModel inline), forme de la réponse (response_model),
   codes d'erreur (HTTPException), et s'il est long-running.
   ATTENTION : la plupart des endpoints sont SYNCHRONES-bloquants (mesure navigateur /
   load test inline) -- ce n'est PAS un pattern generate->poll, marque async=false.
4. Auth : il n'y a AUCUNE authentification sur l'API. Le seul garde-fou est
   `AUTH_ALLOWLIST` (gate d'hôte via `engine/app/authz.py`) appliqué aux endpoints
   intrusifs (loadtest, ramp, server-scan, security-scan, bulk -> 403 hors allowlist).
   Documente cela explicitement.
5. Liste les variables d'env nécessaires (depuis `engine/app/config.py` Settings +
   `engine/.env.example`) -- noms uniquement, JAMAIS les valeurs.
6. Détecte la base URL de prod (README, Dockerfile, docs). Si introuvable -> UNKNOWN
   (self-host : localhost:8000 Docker / localhost:8200 run-dashboard.sh).
7. Note les flux multi-étapes (catalog -> bulk, regions -> multi-region, schedules -> alerts).

Écris le résultat dans NEO_CONNECTOR.md à la racine, AVEC EXACTEMENT cette structure :

# NEO_CONNECTOR -- <nom du projet>
- service: <slug>
- base_url_prod: <url ou UNKNOWN>
- auth: <type: x-api-key | Bearer | cookie | none> ; header: <nom> ; env_var: <NOM_VAR>
- env_required: [LISTE_DES_NOMS]
- generated_at: <laisser vide, NeoBot le datera>

## Endpoints
Pour CHAQUE endpoint, un bloc :
### <METHOD> <path>
- auth: <oui/non + comment>
- async: <true/false> (true si generate->poll)
- input: <table param | type | requis | description>
- output: <forme JSON résumée>
- errors: <codes + sens>
- example_curl: <exemple réel d'appel>

## Flows
Séquences multi-étapes (ex: 1. POST /clients -> 2. POST /projects -> 3. POST /bulk).

## Gaps
Tout ce qui est UNKNOWN ou ambigu, avec le fichier à vérifier.

## Not part of the HTTP API (do NOT wire as Neo HTTP tools)
La CLI Typer, l'autoclicker desktop, le scaffold Next.js.

Termine par un récap : nombre d'endpoints trouvés, combien sont déjà couverts vs nouveaux,
et le rappel "pas d'auth + pas de host prod public => n'exposer que sur instance loopback/de confiance".
