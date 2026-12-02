# La méthode Bullet Journal

Cette page relie le vocabulaire de la méthode aux classes de la
bibliothèque.

## Les pages du journal

| Page | Rôle | Classe |
|---|---|---|
| Index | Table des matières du journal | {meth}`BulletJournal.index <bujo.journal.journal.BulletJournal.index>` |
| Future Log | Ce qui est prévu pour les mois à venir | {class}`~bujo.journal.future_log.FutureLog` |
| Monthly Log | Vue d'un mois : calendrier et tâches du mois | {class}`~bujo.journal.monthly_log.MonthlyLog` |
| Daily Log | Journal du jour, rempli au fil de l'eau | {class}`~bujo.journal.daily_log.DailyLog` |
| Collection | Page thématique libre | {class}`~bujo.journal.collection.Collection` |

Les trois logs datés couvrent trois horizons de temps :

| Log | Horizon | Exemple |
|---|---|---|
| Daily Log | aujourd'hui | « Rendre le TP » |
| Monthly Log | ce mois-ci, sans jour précis | « Payer le loyer » |
| Future Log | les mois suivants | « Mars : réserver les vacances » |

**Le Future Log** évite d'encombrer les pages du jour avec ce qui
concerne un mois lointain. Sur papier, c'est une double page découpée en
une case par mois à venir. Au début de chaque mois, on recopie le
contenu de sa case dans la page du mois : rien n'est oublié. Dans la
bibliothèque, ce report est
{meth}`~bujo.journal.journal.BulletJournal.pull_from_future_log`.

Dans l'application, chaque page suit cette répartition :

| Page | Contenu |
|---|---|
| Jour | le journal d'aujourd'hui, écrit au fil de l'eau ; les jours passés restent consultables |
| Mois | le mois en cours : calendrier et liste des tâches ; un jour à venir de ce mois se choisit dans le calendrier |
| Futur | les mois suivants : calendrier pour choisir un mois et un jour, et tout ce qui est prévu |

La page *Futur* liste tout ce qui est prévu pour les mois suivants, y
compris une tâche migrée vers un jour lointain :
{meth}`~bujo.journal.journal.BulletJournal.future_overview`.

## Les symboles du rapid logging

| Symbole | Signification | Dans le code |
|---|---|---|
| `•` | Tâche à faire | `TaskStatus.TODO` |
| `×` | Tâche terminée | `TaskStatus.DONE` |
| `>` | Tâche migrée | `TaskStatus.MIGRATED` |
| `<` | Tâche planifiée dans le Future Log | `TaskStatus.SCHEDULED` |
| `• ~~tâche~~` | Tâche abandonnée (nom barré) | `TaskStatus.CANCELLED` |
| `○` | Événement | {class}`~bujo.models.event.Event` |
| `–` | Note | {class}`~bujo.models.note.Note` |
| `*` | Signifiant : priorité | `Signifier.PRIORITY` |
| `!` | Signifiant : idée, inspiration | `Signifier.INSPIRATION` |

## Le cycle de vie d'une tâche

```text
TODO --complete()--> DONE ------reopen()--> TODO
TODO --cancel()----> CANCELLED --reopen()--> TODO
TODO --migrate()---> MIGRATED   (définitif)
TODO --schedule()--> SCHEDULED  (définitif)
```

Toute autre transition lève
{class}`~bujo.exceptions.InvalidStateTransitionError`. Une tâche migrée
ou planifiée ne peut plus changer d'état, car une copie existe déjà dans
la page d'arrivée : c'est cette copie qui continue sa vie.

## La migration

La migration est le geste central de la méthode : en fin de journée ou de
mois, chaque tâche non terminée est migrée, planifiée ou abandonnée.

| Geste | Méthode |
|---|---|
| Reporter une tâche à un autre jour | {meth}`~bujo.journal.journal.BulletJournal.migrate_task` |
| Reporter toutes les tâches du jour | {meth}`~bujo.journal.journal.BulletJournal.migrate_day` |
| Reporter une tâche à un mois ultérieur | {meth}`~bujo.journal.journal.BulletJournal.migrate_task_to_month` |
| Fin de mois : tout reporter au mois suivant | {meth}`~bujo.journal.journal.BulletJournal.migrate_month` |
| Planifier dans le Future Log | {meth}`~bujo.journal.journal.BulletJournal.schedule_task` |
| Début de mois : récupérer ce qui était planifié | {meth}`~bujo.journal.journal.BulletJournal.pull_from_future_log` |
| Abandonner | {meth}`~bujo.journal.journal.BulletJournal.cancel_task` |

Dans tous les cas, la tâche d'origine reste dans sa page avec son nouveau
symbole, et une copie à faire est créée à l'arrivée, avec un **nouvel
identifiant**. C'est pour cela que les entrées sont désignées par
identifiant et non par nom : la même tâche peut apparaître plusieurs fois.
