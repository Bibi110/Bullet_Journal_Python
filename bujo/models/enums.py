"""Énumérations et symboles du rapid logging.

Ce module regroupe les valeurs fixes de la méthode Bullet Journal : les
états d'une tâche, les signifiants et les symboles affichés devant chaque
entrée.
"""

from enum import Enum


class TaskStatus(Enum):
    """États possibles d'une tâche.

    Attributes:
        TODO: tâche à faire.
        DONE: tâche terminée.
        MIGRATED: tâche reportée à un autre jour ou à un autre mois.
        SCHEDULED: tâche planifiée dans le Future Log.
        CANCELLED: tâche abandonnée.
    """

    TODO = "TODO"
    DONE = "DONE"
    MIGRATED = "MIGRATED"
    SCHEDULED = "SCHEDULED"
    CANCELLED = "CANCELLED"


class Signifier(Enum):
    """Signifiants placés devant une entrée pour la faire ressortir.

    La valeur de chaque membre est le symbole affiché.

    Attributes:
        NONE: aucun signifiant.
        PRIORITY: entrée prioritaire (``*``).
        INSPIRATION: idée, inspiration (``!``).
    """

    NONE = ""
    PRIORITY = "*"
    INSPIRATION = "!"


# Symbole affiché pour chaque état de tâche. Une tâche abandonnée garde la
# puce « à faire » : c'est son nom barré qui indique l'abandon.
TASK_SYMBOLS: dict[TaskStatus, str] = {
    TaskStatus.TODO: "•",
    TaskStatus.DONE: "×",
    TaskStatus.MIGRATED: ">",
    TaskStatus.SCHEDULED: "<",
    TaskStatus.CANCELLED: "•",
}

EVENT_SYMBOL: str = "○"
NOTE_SYMBOL: str = "–"
