# Bullet Journal Python

Bibliothèque Python de Bullet Journal : tâches, événements et notes,
Daily / Monthly / Future Logs, collections, migration, sauvegarde JSON,
export Markdown, recherche, et une interface web pour ordinateur,
tablette et téléphone.

```python
from bujo import BulletJournal, Signifier, render_log

journal = BulletJournal()
task = journal.add_task("Réviser le partiel", signifier=Signifier.PRIORITY)
journal.add_note("Relire le chapitre 3 d'abord")
journal.complete_task(task.id)
print(render_log(journal.get_or_create_daily_log(task.log_date)))
```

## Lancer en un clic

Double-cliquer **`Lancer BuJo.bat`** (Windows), `lancer.command` (macOS)
ou `lancer.sh` (Linux). La première fois, l'installation se fait seule ;
ensuite le journal démarre et s'ouvre dans le navigateur. Python 3.10 ou
plus récent est requis.

Sur téléphone : page **Sur mon téléphone** du journal, scanner le QR
code, puis ajouter le journal à l'écran d'accueil
([guide](docs/utilisation.md)).

## Installer et utiliser en ligne de commande

```bash
python -m venv .venv
.venv\Scripts\activate              # Windows
source .venv/bin/activate           # Linux, macOS
pip install -r requirements-dev.txt
pip install -e ".[web]"
```

Avec Anaconda : `conda env create -f environment.yml`, puis
`conda activate bujo`.

| Commande | Effet |
|---|---|
| `python main.py` | Démonstration ; écrit `logs/debug.log` et `logs/errors.log` |
| `bujo-start` | Journal accessible à tous les appareils, navigateur ouvert |
| `bujo-web` | Journal sur cet ordinateur seulement (<http://localhost:8000>) |
| `docker compose up --build` | Journal dans un conteneur Docker |
| `pytest --cov=bujo` | Tests et couverture |
| `flake8 bujo tests main.py docs/conf.py` | PEP 8 et présence des docstrings |
| `sphinx-build -b html docs docs/_build/html` | Documentation HTML |

## Documentation

Dans [`docs/`](docs/index.md), en Markdown, générée en HTML par Sphinx :

- [Utiliser le journal](docs/utilisation.md) : lancer en un clic,
  téléphone et tablette, gestes de l'interface
- [La méthode Bullet Journal](docs/methode.md) : pages, Future Log,
  symboles, cycle de vie, migration
- [Développer](docs/developpement.md) : bibliothèque, architecture,
  tests, CI, Docker, PyPI
- [Référence de l'API](docs/api.md) : générée depuis les docstrings

## Fonctionnalités

| Niveau | Fonctionnalité | Où |
|---|---|---|
| 1 | Ajouter, terminer, supprimer, lister les tâches | `BulletJournal` |
| 1 | Cycle de vie : à faire, terminée, migrée, planifiée, abandonnée | `Task` |
| 1 | Tâches, événements (date, heure), notes | `bujo.models` |
| 2 | Daily Logs et Monthly Logs | `bujo.journal` |
| 2 | Migration d'un jour à l'autre, d'un mois au suivant | `migrate_task`, `migrate_day`, `migrate_month` |
| 2 | Signifiants priorité `*` et idée `!` | `Signifier` |
| 2 | Affichage avec les symboles du rapid logging | `render_log` |
| 3 | Future Log et planification | `FutureLog`, `schedule_task` |
| 3 | Index et collections | `index()`, `Collection` |
| 3 | Sauvegarde et rechargement JSON | `save_journal`, `load_journal` |
| 3 | Export Markdown d'un log ou d'un mois | `log_to_markdown`, `month_to_markdown` |
| 3 | Recherche par type, état, signifiant, période, mot-clé | `search` |
| Bonus | Saisie rapide et rattrapage des tâches oubliées | `parse_quick_entry`, `migrate_pending` |
| Bonus | Interface web, lancement en un clic, Docker, PyPI, CI/CD | `bujo.web`, `Dockerfile`, `.github/` |

## Intégration continue

À chaque push, GitHub Actions (`.github/workflows/ci.yml`) vérifie PEP 8,
la présence des docstrings, les tests (couverture minimale 90 %) et la
génération de la documentation.

## Publier une version sur PyPI

Préparation, une seule fois : créer un jeton d'API sur
<https://test.pypi.org> et sur <https://pypi.org>, puis les ajouter dans
*Settings → Secrets and variables → Actions* du dépôt GitHub sous les
noms `TEST_PYPI_API_TOKEN` et `PYPI_API_TOKEN`.

Pour chaque version :

1. mettre à jour `__version__` dans `bujo/__init__.py` (par exemple
   `"0.2.0"`) et fusionner dans `main` ;
2. créer et envoyer le tag correspondant :

   ```bash
   git tag v0.2.0
   git push origin v0.2.0
   ```

Le pipeline `.github/workflows/publish.yml` teste, construit, vérifie le
package dans un environnement vierge, puis le publie sur TestPyPI et sur
PyPI. Détails : [Développer](docs/developpement.md), section « Docker et PyPI ».

## Structure

```
bujo/
├── models/        entrées : Entry, Task, Event, Note
├── journal/       logs, collections, index, BulletJournal
├── storage/       sauvegarde JSON
├── display/       affichage texte et Markdown
├── web/           interface web, lanceur, QR code
├── quick.py       saisie rapide
├── search.py      recherche
├── exceptions.py
└── logging_config.py
tests/             tests pytest
docs/              documentation (Markdown, Sphinx)
logs/              fichiers de log produits par main.py
```
