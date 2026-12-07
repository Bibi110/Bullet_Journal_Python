"""Recherche d'entrées dans le journal."""

from datetime import date

from bujo.journal.journal import BulletJournal
from bujo.models.entry import Entry
from bujo.models.enums import Signifier, TaskStatus
from bujo.models.task import Task


def search(
    journal: BulletJournal,
    entry_type: type[Entry] | None = None,
    signifier: Signifier | None = None,
    status: TaskStatus | None = None,
    start: date | None = None,
    end: date | None = None,
    keyword: str | None = None,
) -> list[Entry]:
    """Recherche des entrées selon des critères combinés.

    Un critère laissé à ``None`` n'est pas appliqué. Une entrée est
    retenue si elle satisfait tous les critères renseignés.

    Args:
        journal: journal dans lequel chercher.
        entry_type: classe d'entrée voulue (``Task``, ``Event`` ou
            ``Note``).
        signifier: signifiant voulu.
        status: état voulu. Ce critère ne retient que des tâches.
        start: premier jour de la période, inclus.
        end: dernier jour de la période, inclus.
        keyword: mot-clé cherché dans le nom et la description, sans
            tenir compte de la casse.

    Returns:
        Les entrées trouvées, de la plus ancienne à la plus récente
        (selon la date du log).

    Example:
        >>> search(journal, entry_type=Task, signifier=Signifier.PRIORITY)
        [Task(...), Task(...)]
    """
    results: list[Entry] = []
    for log in journal.all_logs():
        for entry in log.entries:
            if _matches(
                entry, entry_type, signifier, status, start, end, keyword
            ):
                results.append(entry)
    # sorted() est stable : à date égale, l'ordre du journal est conservé.
    return sorted(results, key=lambda entry: entry.log_date)


def _matches(
    entry: Entry,
    entry_type: type[Entry] | None,
    signifier: Signifier | None,
    status: TaskStatus | None,
    start: date | None,
    end: date | None,
    keyword: str | None,
) -> bool:
    """Indique si une entrée satisfait tous les critères renseignés.

    Args:
        entry: entrée à tester.
        entry_type: classe d'entrée voulue, ou ``None``.
        signifier: signifiant voulu, ou ``None``.
        status: état de tâche voulu, ou ``None``.
        start: premier jour de la période, ou ``None``.
        end: dernier jour de la période, ou ``None``.
        keyword: mot-clé, ou ``None``.

    Returns:
        ``True`` si aucun critère renseigné n'écarte l'entrée.
    """
    if entry_type is not None and not isinstance(entry, entry_type):
        return False
    if signifier is not None and entry.signifier != signifier:
        return False
    if status is not None:
        if not isinstance(entry, Task) or entry.status != status:
            return False
    if start is not None and entry.log_date < start:
        return False
    if end is not None and entry.log_date > end:
        return False
    if keyword:
        text = (entry.name + " " + entry.description).lower()
        if keyword.strip().lower() not in text:
            return False
    return True
