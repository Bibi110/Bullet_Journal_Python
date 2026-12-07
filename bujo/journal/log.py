"""Classe de base des logs du journal."""

from abc import ABC, abstractmethod

from bujo.exceptions import EntryNotFoundError, InvalidDateError
from bujo.models.entry import Entry
from bujo.models.enums import TaskStatus
from bujo.models.event import Event
from bujo.models.note import Note
from bujo.models.task import Task


class Log(ABC):
    """Page du journal contenant des entrées.

    Daily Log, Monthly Log, Future Log et collections partagent le même
    fonctionnement : on y ajoute, retrouve et retire des entrées. Chaque
    classe dérivée précise seulement son titre et les entrées qu'elle
    accepte.

    Les entrées sont rangées dans un dictionnaire indexé par identifiant :
    la recherche par identifiant est immédiate, et un dictionnaire Python
    conserve l'ordre d'ajout, donc l'ordre d'écriture dans le journal.
    """

    def __init__(self) -> None:
        """Crée un log vide."""
        self._entries: dict[str, Entry] = {}

    @property
    @abstractmethod
    def title(self) -> str:
        """Titre du log, affiché en tête de page."""

    @abstractmethod
    def accepts(self, entry: Entry) -> bool:
        """Indique si une entrée a sa place dans ce log.

        Args:
            entry: entrée à tester.

        Returns:
            ``True`` si la date de l'entrée est compatible avec le log.
        """

    @property
    def entries(self) -> list[Entry]:
        """Entrées du log, dans l'ordre d'ajout.

        La liste retournée est une copie : la modifier ne modifie pas le
        log.
        """
        return list(self._entries.values())

    def add_entry(self, entry: Entry) -> None:
        """Ajoute une entrée au log.

        Args:
            entry: entrée à ajouter.

        Raises:
            InvalidDateError: si la date de l'entrée ne correspond pas au
                log (voir :meth:`accepts`).
        """
        if not self.accepts(entry):
            raise InvalidDateError(
                f"La date {entry.log_date.isoformat()} ne correspond pas "
                f"au log « {self.title} »."
            )
        self._entries[entry.id] = entry

    def has_entry(self, entry_id: str) -> bool:
        """Indique si le log contient l'entrée demandée.

        Args:
            entry_id: identifiant de l'entrée.

        Returns:
            ``True`` si l'entrée est dans ce log.
        """
        return entry_id in self._entries

    def get_entry(self, entry_id: str) -> Entry:
        """Retourne une entrée du log.

        Args:
            entry_id: identifiant de l'entrée.

        Returns:
            L'entrée correspondante.

        Raises:
            EntryNotFoundError: si le log ne contient pas cette entrée.
        """
        if entry_id not in self._entries:
            raise EntryNotFoundError(f"Entrée {entry_id} introuvable.")
        return self._entries[entry_id]

    def replace_entry(self, entry: Entry) -> Entry:
        """Remplace une entrée par une autre portant le même identifiant.

        L'entrée garde sa place dans le log (un dictionnaire Python
        conserve la position d'une clé déjà présente).

        Args:
            entry: nouvelle entrée, de même identifiant que l'ancienne.

        Returns:
            L'entrée remplacée.

        Raises:
            EntryNotFoundError: si le log ne contient pas cet identifiant.
        """
        old = self.get_entry(entry.id)
        self._entries[entry.id] = entry
        return old

    def remove_entry(self, entry_id: str) -> Entry:
        """Retire une entrée du log.

        Args:
            entry_id: identifiant de l'entrée.

        Returns:
            L'entrée retirée.

        Raises:
            EntryNotFoundError: si le log ne contient pas cette entrée.
        """
        if entry_id not in self._entries:
            raise EntryNotFoundError(f"Entrée {entry_id} introuvable.")
        return self._entries.pop(entry_id)

    def get_tasks(self) -> list[Task]:
        """Retourne toutes les tâches du log, quel que soit leur état."""
        return [e for e in self._entries.values() if isinstance(e, Task)]

    def get_todo_tasks(self) -> list[Task]:
        """Retourne les tâches en cours, c'est-à-dire encore à faire."""
        return [
            task for task in self.get_tasks()
            if task.status == TaskStatus.TODO
        ]

    def get_events(self) -> list[Event]:
        """Retourne les événements du log."""
        return [e for e in self._entries.values() if isinstance(e, Event)]

    def get_notes(self) -> list[Note]:
        """Retourne les notes du log."""
        return [e for e in self._entries.values() if isinstance(e, Note)]

    def __len__(self) -> int:
        """Retourne le nombre d'entrées du log."""
        return len(self._entries)
