# CLAUDE.md -- ClickGenerator

ClickGenerator is a self-host load-testing / synthetic-monitoring / SEO+a11y+security
audit platform: a **FastAPI** engine (`engine/app`, Python 3.13, Playwright + SQLAlchemy
async) with a zero-build web dashboard, a Typer CLI, plus two unrelated extras
(`click.py`/`autoclicker/` desktop autoclicker, `web/` Next.js scaffold).

## Neo Connector (auto)
Ce projet expose `NEO_CONNECTOR.md` : le manifeste machine-lisible de TOUS ses
endpoints/auth/env, consommé par NeoBot (l'agent Neo de SoClose) pour se câbler
automatiquement.
- RÈGLE : à chaque ajout/suppression/modif d'un endpoint, d'une auth ou d'une env var,
  régénère le manifeste via `/neo-connector` (ou le prompt dans `.claude/skills/neo-connector`).
- Ne jamais éditer `NEO_CONNECTOR.md` à la main : il est généré.
- Le hook pre-commit (`.git/hooks/pre-commit`) avertit si des routes ont changé sans MAJ du manifeste.
- Source de vérité des endpoints : `engine/app/routes/*.py` + `engine/app/main.py` ;
  auth/env : `engine/app/config.py` + `engine/app/authz.py`.
- IMPORTANT (à conserver dans le manifeste) : l'API HTTP n'a **aucune auth** ; le seul
  garde-fou est `AUTH_ALLOWLIST` (gate d'hôte sur loadtest/ramp/server-scan/security-scan/bulk).
  Pas de webhook, pas de WebSocket/SSE, pas de host de prod public connu.
