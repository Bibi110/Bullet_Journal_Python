# Bullet Journal Python

`bujo` est une bibliothèque Python qui modélise un Bullet Journal : des
tâches, des événements et des notes, rangés dans des Daily Logs, des
Monthly Logs, un Future Log et des collections. Elle applique les règles
de la méthode (cycle de vie des tâches, migration, planification) et
fournit la sauvegarde JSON, l'export Markdown, la recherche, et une
interface web utilisable sur ordinateur, tablette et téléphone.

```python
from bujo import BulletJournal, Signifier, render_log

journal = BulletJournal()
task = journal.add_task("Réviser le partiel", signifier=Signifier.PRIORITY)
journal.add_note("Relire le chapitre 3 d'abord")
journal.complete_task(task.id)
print(render_log(journal.get_or_create_daily_log(task.log_date)))
```

| Page | Contenu |
|---|---|
| [Utiliser le journal](utilisation.md) | Lancer en un clic, téléphone et tablette, gestes de l'interface |
| [La méthode Bullet Journal](methode.md) | Pages du journal, Future Log, symboles, cycle de vie, migration |
| [Développer](developpement.md) | Bibliothèque dans du code, architecture, tests, CI, Docker, PyPI |
| [Référence de l'API](api.md) | Toutes les classes et fonctions, générées depuis les docstrings |

```{toctree}
:hidden:

utilisation
methode
developpement
api
```
