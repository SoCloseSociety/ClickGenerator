# Contribuer à ClickGenerator

Merci de votre intérêt ! Toute contribution (code, doc, tests, idées) est la
bienvenue.

## Démarrer

```bash
cd engine
python3.13 -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
playwright install chromium
pytest -q                 # vérifier que tout passe
```

## Avant d'ouvrir une Pull Request

1. **Discuter d'abord** pour les grosses features : ouvrez une issue.
2. **Lint** : `ruff check app tests` doit être clean.
3. **Tests** : `pytest` doit être vert. Ajoutez des tests pour tout nouveau
   comportement (les tests qui lancent un navigateur sont marqués
   `@pytest.mark.integration`).
4. **Style** : suivez le style existant (français pour les commentaires/docs,
   noms explicites, fonctions courtes). Pas de secret en dur, jamais.
5. **Sécurité** : aucune contribution ne doit ajouter de capacité offensive
   non bornée (voir [SECURITY.md](SECURITY.md)). Les fonctions intrusives
   passent par le garde-fou `authz` et gardent leurs caps.

## Périmètre des PR

- Une PR = un sujet. Petits commits clairs.
- Mettez à jour la doc (`docs/`) et le `README` si le comportement change.
- N'ajoutez pas d'artefacts générés (DB, screenshots, `node_modules`, `venv`).

## Idées de contributions

- Compléter le dashboard Next.js multi-tenant (`web/`).
- Intégrations optionnelles (Lighthouse, CrUX, k6) en subprocess derrière le gate.
- Export de rapports brandés, graphes de tendances.
- Backends de stockage / files de jobs (Celery, arq).

## Licence des contributions

En contribuant, vous acceptez que votre code soit publié sous licence
[MIT](LICENSE).
