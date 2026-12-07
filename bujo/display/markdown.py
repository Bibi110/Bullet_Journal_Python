"""Export d'un log ou d'un mois au format Markdown."""

import logging
from pathlib import Path

from bujo.exceptions import StorageError
from bujo.journal.journal import BulletJournal
from bujo.journal.log import Log
from bujo.journal.monthly_log import MONTH_NAMES, check_month
from bujo.models.entry import Entry

logger = logging.getLogger(__name__)


def _entry_to_markdown(entry: Entry) -> str:
    """Convertit une entrée en élément de liste Markdown.

    Args:
        entry: entrée à convertir.

    Returns:
        Une ligne commençant par ``"- "``, suivie de la description si
        elle existe.
    """
    # L'astérisque est le signifiant « priorité », mais aussi le caractère
    # d'emphase de Markdown : on l'échappe pour qu'il s'affiche tel quel.
    line = "- " + str(entry).replace("*", "\\*")
    if entry.description:
        line += " : " + entry.description.replace("*", "\\*")
    return line


def log_to_markdown(log: Log, heading_level: int = 1) -> str:
    """Convertit un log en texte Markdown.

    Args:
        log: log à exporter.
        heading_level: niveau du titre (1 pour ``#``, 2 pour ``##``…).

    Returns:
        Le titre du log suivi d'une liste de ses entrées.
    """
    lines = ["#" * heading_level + " " + log.title, ""]
    if len(log) == 0:
        lines.append("*Aucune entrée.*")
    for entry in log.entries:
        lines.append(_entry_to_markdown(entry))
    return "\n".join(lines) + "\n"


def month_to_markdown(journal: BulletJournal, year: int, month: int) -> str:
    """Convertit un mois entier en texte Markdown.

    Le document contient le Monthly Log, s'il existe, puis chaque Daily
    Log du mois.

    Args:
        journal: journal à exporter.
        year: année.
        month: mois, de 1 à 12.

    Returns:
        Le document Markdown du mois.

    Raises:
        InvalidDateError: si le mois n'existe pas.
    """
    check_month(year, month)
    parts = [f"# {MONTH_NAMES[month - 1]} {year}\n"]
    for monthly in journal.monthly_logs:
        if (monthly.year, monthly.month) == (year, month):
            parts.append("## Tâches et événements du mois\n")
            for entry in monthly.entries:
                parts.append(_entry_to_markdown(entry))
            parts.append("")
    for daily in journal.get_daily_logs_of_month(year, month):
        parts.append(log_to_markdown(daily, heading_level=2))
    return "\n".join(parts)


def export_markdown(text: str, path: str | Path) -> None:
    """Écrit un texte Markdown dans un fichier.

    Args:
        text: contenu produit par :func:`log_to_markdown` ou
            :func:`month_to_markdown`.
        path: chemin du fichier. Les dossiers manquants sont créés.

    Raises:
        StorageError: si le fichier ne peut pas être écrit.
    """
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    except OSError as error:
        logger.error("Export impossible dans %s : %s", path, error)
        raise StorageError(f"Export impossible dans {path}.") from error
    logger.info("Export Markdown écrit dans %s", path)
