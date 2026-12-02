# Développer

Utiliser la bibliothèque dans du code, comprendre son organisation, la tester et la déployer. La référence complète des classes et fonctions est dans [Référence de l'API](api.md).

## La bibliothèque

Tous les exemples supposent :

```python
from datetime import date, time
from bujo import BulletJournal, Note, Signifier, Task

journal = BulletJournal()
```

Le point d'entrée est {class}`~bujo.journal.journal.BulletJournal` : il
range chaque entrée dans le bon log et applique les règles de la méthode.

### Niveau 1 : la To-Do List

```python
# Ajouter (au journal du jour si aucune date n'est donnée)
task = journal.add_task("Faire les courses", "Pain, lait")

# Afficher les tâches en cours
for t in journal.get_todo_tasks():
    print(t.id, t.name)

# Terminer
journal.complete_task(task.id)

# Supprimer
journal.remove_entry(task.id)
```

Les trois types d'entrées :

```python
journal.add_task("Réviser", log_date=date(2026, 11, 24))
journal.add_event("Réunion", log_date=date(2026, 11, 24),
                  event_time=time(14, 30))
journal.add_note("Idée d'architecture")
```

### Niveau 2 : logs, migration, signifiants, affichage

```python
from bujo import render_log

day = date(2026, 11, 24)
task = journal.add_task("Finir le TP", log_date=day,
                        signifier=Signifier.PRIORITY)

# Migrer une tâche, ou toute la journée, vers le lendemain
copy = journal.migrate_task(task.id, date(2026, 11, 25))
journal.migrate_day(day, date(2026, 11, 25))

# Monthly Log et migration de fin de mois
journal.add_monthly_entry(Task("Payer le loyer", log_date=date(2026, 11, 1)))
journal.migrate_month(2026, 11)        # tout passe en décembre

print(render_log(journal.get_daily_log(day)))
```

Résultat :

```text
Journal du 24/11/2026
=====================
* > Finir le TP
```

### Niveau 3 : Future Log, collections, sauvegarde, export, recherche

```python
from bujo import (load_journal, save_journal, search,
                  month_to_markdown, export_markdown)

# Planifier dans le Future Log, puis récupérer au début du mois
journal.schedule_task(copy.id, 2027, 3)
journal.pull_from_future_log(2027, 3)

# Collections et index
journal.create_collection("Lecture")
journal.add_to_collection("Lecture", Note("Dune", "Frank Herbert"))
for line in journal.index():
    print(line.kind, line.title, line.entry_count)

# Sauvegarde et rechargement JSON
save_journal(journal, "data/journal.json")
journal = load_journal("data/journal.json")

# Export Markdown d'un mois
export_markdown(month_to_markdown(journal, 2026, 11), "novembre.md")

# Recherche multicritère
search(journal, entry_type=Task, signifier=Signifier.PRIORITY,
       start=date(2026, 11, 1), end=date(2026, 11, 30), keyword="TP")
```

### Saisie rapide et rattrapage

La fonction {func}`~bujo.quick.parse_quick_entry` lit une entrée écrite
comme dans le carnet, en une ligne :

```python
from bujo import parse_quick_entry

quick = parse_quick_entry("* o 14:30 Réunion de projet")
quick.kind        # "event"
quick.signifier   # Signifier.PRIORITY
quick.event_time  # time(14, 30)
quick.name        # "Réunion de projet"
```

Les tâches oubliées les jours précédents se retrouvent et se reportent
d'un coup :

```python
journal.get_pending_tasks(date.today())   # tâches restées ouvertes
journal.migrate_pending(date.today())     # toutes reportées à aujourd'hui
```

### Modifier une entrée, retrouver une tâche reportée

```python
# Corriger une entrée sans changer son identifiant ni son état
journal.edit_entry(task.id, name="Rendre le TP", signifier=Signifier.PRIORITY)
journal.edit_entry(event.id, event_time=time(16, 0))   # None retire l'heure

# Une tâche migrée ou planifiée sait où elle est partie
journal.migrate_task(task.id, date(2026, 11, 25))
task.destination          # "2026-11-25" (un jour) ou "2027-03" (un mois)
```

### Gestion des erreurs

Toutes les erreurs héritent de {class}`~bujo.exceptions.BujoError` :

```python
from bujo import BujoError, InvalidStateTransitionError

try:
    journal.complete_task(task.id)
except InvalidStateTransitionError as error:
    print("Impossible :", error)
except BujoError as error:
    print("Erreur du journal :", error)
```

### Journalisation

La bibliothèque écrit ses messages avec le module `logging` mais ne
crée aucun fichier d'elle-même. Pour obtenir les fichiers de log,
l'application appelle une fois :

```python
from bujo import setup_logging
setup_logging("logs")
```

Deux fichiers sont alors produits :

- `logs/debug.log` : toutes les actions (niveau DEBUG et plus) ;
- `logs/errors.log` : uniquement les niveaux ERROR et CRITICAL.

## Architecture

### Organisation du code

```text
bujo/
├── __init__.py          API publique : tout s'importe depuis « bujo »
├── exceptions.py        exceptions personnalisées
├── logging_config.py    fichiers de log debug.log et errors.log
├── quick.py             saisie rapide (syntaxe du carnet)
├── search.py            recherche multicritère
├── models/              modèle des entrées
│   ├── enums.py         TaskStatus, Signifier, symboles
│   ├── entry.py         Entry (classe abstraite)
│   ├── task.py          Task et son cycle de vie
│   ├── event.py         Event
│   └── note.py          Note
├── journal/             organisation du journal
│   ├── log.py           Log (classe abstraite)
│   ├── daily_log.py     DailyLog
│   ├── monthly_log.py   MonthlyLog
│   ├── future_log.py    FutureLog
│   ├── collection.py    Collection
│   ├── index.py         IndexLine
│   └── journal.py       BulletJournal
├── storage/             persistance
│   └── json_storage.py  sauvegarde et chargement JSON
├── display/             affichage
│   ├── rapid_logging.py affichage texte avec symboles
│   └── markdown.py      export Markdown
└── web/                 interface web
    ├── app.py           pages et actions (Flask)
    ├── launcher.py      lancement en un clic
    ├── network.py       adresse locale, QR code
    ├── templates/       gabarits HTML (Jinja)
    └── static/          style, script, icônes
```

Les dépendances vont dans un seul sens : `models` ne connaît rien du
reste, `journal` utilise `models`, et `storage`, `display`, `search` et
`web` utilisent les deux. On peut ainsi remplacer l'interface ou le
format de sauvegarde sans toucher au cœur.

### Modèle objet

```text
         Entry (abstraite)                 Log (abstraite)
        /      |       \             /      |        |        \
     Task    Event    Note      DailyLog MonthlyLog FutureLog Collection

BulletJournal
  ├── dict[date, DailyLog]
  ├── dict[(année, mois), MonthlyLog]
  ├── FutureLog
  └── dict[nom, Collection]
```

**Héritage et polymorphisme.** `Entry` porte l'identifiant, le nom, la
description, les dates et le signifiant. Chaque classe dérivée définit
son `symbol` et sa méthode `format_entry()` : l'affichage appelle
`str(entry)` sans savoir de quel type d'entrée il s'agit. De même,
chaque log définit `accepts()` : un Daily Log n'accepte que son jour,
un Monthly Log que son mois, une collection tout.

**Encapsulation.** L'identifiant, les dates et l'état d'une tâche sont
en lecture seule (propriétés sans setter). L'état ne change que par les
méthodes de transition, qui vérifient la table `ALLOWED_TRANSITIONS`.
Le nom est validé à chaque modification.

### Choix de conception

**Identifiant unique.** Chaque entrée reçoit un UUID. Deux tâches
peuvent porter le même nom, et une tâche migrée réapparaît avec un
nouvel identifiant ; la recherche par nom
({meth}`~bujo.journal.journal.BulletJournal.find_by_name`) n'est qu'une
facilité.

**Dictionnaires.** Les entrées d'un log sont rangées dans un
dictionnaire indexé par identifiant : la recherche est immédiate et
l'ordre d'insertion, garanti par Python, donne l'ordre d'écriture du
journal. Les logs eux-mêmes sont indexés par date, par mois ou par nom.

**Migration par copie.** Migrer ne déplace pas la tâche : l'original
reste avec le symbole `>` ou `<`, et une copie à faire est créée à
l'arrivée. C'est ce que fait la méthode sur papier, et l'historique est
conservé.

**Vérifier avant de modifier.** Les méthodes de migration contrôlent les
dates avant de changer l'état : en cas d'erreur, la tâche reste intacte.

**JSON plutôt que pickle.** Charger un fichier pickle peut exécuter du
code arbitraire ; un fichier JSON est lisible et sans danger. La
sauvegarde écrit d'abord un fichier temporaire, puis le substitue à
l'ancien en une seule opération : une coupure en pleine écriture ne
corrompt pas le journal.

**La bibliothèque ne configure pas les logs.** Elle émet ses messages
via `logging.getLogger(__name__)` ; c'est l'application qui choisit où
les écrire avec {func}`~bujo.logging_config.setup_logging`. Une
bibliothèque qui créerait ses propres fichiers imposerait son choix à
tous ses utilisateurs.

## Tests, qualité et CI

### Tests

Les tests (dossier `tests/`) utilisent pytest. Un fichier de test
correspond à un composant :

| Fichier | Ce qui est testé |
|---|---|
| `test_entries.py` | Entrées : validation du nom et des dates, affichage, attributs en lecture seule |
| `test_task.py` | Cycle de vie : toutes les transitions permises et interdites |
| `test_logs.py` | Daily, Monthly, Future Log et collections |
| `test_journal.py` | Ajout, suppression, terminer, abandonner, collections, index |
| `test_migration.py` | Migration d'une tâche, d'un jour, d'un mois ; planification |
| `test_storage.py` | Sauvegarde, rechargement, fichiers corrompus |
| `test_display.py` | Rapid logging et export Markdown |
| `test_search.py` | Recherche par chaque critère et critères combinés |
| `test_logging.py` | Fichiers debug.log et errors.log |
| `test_quick.py` | Saisie rapide : préfixes, heures, cas limites |
| `test_web.py` | Toutes les pages et actions de l'interface web |
| `test_launcher.py` | Lanceur en un clic, adresse locale, QR code |

```bash
pytest                                      # lancer les tests
pytest --cov=bujo --cov-report=term-missing # avec la couverture
pytest --cov=bujo --cov-report=html         # rapport dans htmlcov/
```

La CI exige une couverture d'au moins 90 %.

### Qualité du code

```bash
flake8 bujo tests main.py docs/conf.py
```

flake8 vérifie PEP 8 (configuration dans `setup.cfg`) et, grâce à
flake8-docstrings, la présence d'une docstring sur chaque module,
classe, fonction et méthode. Les docstrings suivent le style Google
(sections `Args`, `Returns`, `Raises`).

### Documentation

```bash
sphinx-build -b html docs docs/_build/html
```

Les pages sont écrites en Markdown dans `docs/` et lues par Sphinx
grâce à l'extension `myst-parser`. La page d'accueil générée est
`docs/_build/html/index.html`. La référence de l'API (`docs/api.md`) est
produite à partir des docstrings.

### Intégration continue

Le fichier `.github/workflows/ci.yml` s'exécute à chaque push et à
chaque Pull Request. Il vérifie :

1. PEP 8 et la présence des docstrings (flake8) ;
2. les tests unitaires sous Python 3.10, 3.12 et 3.13, avec une
   couverture d'au moins 90 % ;
3. la génération de la documentation, sans avertissement.

### Travail en équipe

- une branche par fonctionnalité, fusionnée dans `main` par Pull
  Request ;
- la CI doit être verte avant la fusion ;
- des messages de commit explicites, au présent : « Ajoute la migration
  de fin de mois ».

## Docker et PyPI

### Docker

Docker emballe l'application et tout ce dont elle a besoin (Python,
Flask, le code) dans une *image*. Cette image fonctionne à l'identique
sur n'importe quelle machine équipée de Docker : plus de « ça marche
chez moi ».

```bash
docker compose up --build
```

L'interface est alors disponible sur <http://localhost:8000>. Le journal
et les fichiers de log sont stockés dans le volume `bujo-data` : ils
survivent à l'arrêt et à la suppression du conteneur.

Sans Compose :

```bash
docker build -t bujo .
docker run -p 8000:8000 -v bujo-data:/data bujo
```

Si la commande `docker` est introuvable (« The term 'docker' is not
recognized »), Docker n'est pas installé : installer **Docker Desktop**
(<https://www.docker.com/products/docker-desktop/>), accepter
l'activation de WSL 2 sous Windows, le lancer, attendre *Engine running*,
puis ouvrir un nouveau terminal. Docker est facultatif : le journal
fonctionne sans lui.

Choix faits dans le `Dockerfile` :

- image `python:3.12-slim`, légère ;
- dépendances installées avant le code, pour profiter du cache Docker ;
- serveur exécuté par un utilisateur sans privilèges, pas par root ;
- données dans `/data`, déclaré comme volume.

### PyPI

PyPI (*Python Package Index*, <https://pypi.org>) est le dépôt public des
packages Python : c'est là que `pip install` va chercher les paquets.
Publier le projet sur PyPI permet à n'importe qui de l'installer avec :

```bash
pip install bullet-journal-python
```

TestPyPI (<https://test.pypi.org>) est une copie de PyPI destinée aux
essais : on y publie d'abord pour vérifier que tout fonctionne, sans
polluer le vrai index. Un numéro de version publié ne peut jamais être
republié, d'où l'intérêt de tester avant.

Le package est décrit dans `pyproject.toml` (nom, version, dépendances,
fichiers inclus, commande `bujo-web`). La version est lue dans
`bujo/__init__.py` (`__version__`).

#### Construction et vérification en local

```bash
python -m build          # crée dist/*.whl et dist/*.tar.gz
twine check dist/*       # vérifie les métadonnées

# Test dans un environnement vierge
python -m venv /tmp/vierge
/tmp/vierge/bin/pip install "dist/bullet_journal_python-0.1.0-py3-none-any.whl[web]"
/tmp/vierge/bin/python -c "import bujo; print(bujo.__version__)"
```

#### Préparation (une seule fois)

1. Créer un compte sur <https://test.pypi.org> et un sur <https://pypi.org>.
2. Sur chacun, créer un jeton d'API (*Account settings* → *API tokens*).
3. Dans le dépôt GitHub, *Settings* → *Secrets and variables* →
   *Actions*, ajouter deux secrets :
   - `TEST_PYPI_API_TOKEN` : le jeton TestPyPI ;
   - `PYPI_API_TOKEN` : le jeton PyPI.

Les jetons ne doivent jamais apparaître dans le code ni dans un commit.

#### Publier une version

Le fichier `.github/workflows/publish.yml` se déclenche à l'envoi d'un
tag de version.

1. Mettre à jour `__version__` dans `bujo/__init__.py`, par exemple
   `"0.2.0"`, et fusionner dans `main`.
2. Créer et envoyer le tag correspondant :

   ```bash
   git tag v0.2.0
   git push origin v0.2.0
   ```

3. Le pipeline lance les tests, vérifie que le tag correspond à la
   version, construit le package, l'installe dans un environnement
   vierge, le publie sur TestPyPI puis sur PyPI. Le suivi se fait dans
   l'onglet *Actions* du dépôt.
