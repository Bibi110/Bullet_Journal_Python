"""Sauvegarde et rechargement du journal au format JSON.

Le JSON est préféré à pickle pour deux raisons : le fichier reste lisible
par un humain, et le charger ne peut pas exécuter de code, alors qu'un
fichier pickle piégé le peut.

Structure du fichier::

    {
        "version": 1,
        "daily_logs": {"2026-11-24": [entrée, ...]},
        "monthly_logs": {"2026-11": [entrée, ...]},
        "future_log": [entrée, ...],
        "collections": {"Lecture": [entrée, ...]}
    }
"""

import json
import logging
import os
from datetime import date, datetime, time
from pathlib import Path
from typing import Any

from bujo.exceptions import BujoError, StorageError
from bujo.journal.journal import BulletJournal
from bujo.journal.log import Log
from bujo.models.entry import Entry
from bujo.models.enums import Signifier, TaskStatus
from bujo.models.event import Event
from bujo.models.note import Note
from bujo.models.task import Task

logger = logging.getLogger(__name__)

FORMAT_VERSION: int = 1


def _entries_to_list(log: Log) -> list[dict[str, Any]]:
    """Convertit les entrées d'un log en liste de dictionnaires.

    Args:
        log: log à convertir.

    Returns:
        Un dictionnaire par entrée, dans l'ordre du log.
    """
    return [entry.to_dict() for entry in log.entries]


def journal_to_dict(journal: BulletJournal) -> dict[str, Any]:
    """Convertit un journal en dictionnaire prêt pour le JSON.

    Args:
        journal: journal à convertir.

    Returns:
        Un dictionnaire ne contenant que des types simples.
    """
    return {
        "version": FORMAT_VERSION,
        "daily_logs": {
            log.log_date.isoformat(): _entries_to_list(log)
            for log in journal.daily_logs
        },
        "monthly_logs": {
            f"{log.year:04d}-{log.month:02d}": _entries_to_list(log)
            for log in journal.monthly_logs
        },
        "future_log": _entries_to_list(journal.future_log),
        "collections": {
            collection.name: _entries_to_list(collection)
            for collection in journal.collections
        },
    }


def entry_from_dict(data: dict[str, Any]) -> Entry:
    """Reconstruit une entrée à partir de son dictionnaire.

    Args:
        data: dictionnaire produit par :meth:`Entry.to_dict`.

    Returns:
        Une tâche, un événement ou une note, selon le champ ``"type"``.

    Raises:
        StorageError: si un champ manque, a une valeur invalide ou si le
            type est inconnu.
    """
    try:
        kind = data["type"]
        # Champs communs aux trois types d'entrées.
        common = {
            "name": data["name"],
            "description": data["description"],
            "log_date": date.fromisoformat(data["log_date"]),
            "signifier": Signifier[data["signifier"]],
            "entry_id": data["id"],
            "creation_date": datetime.fromisoformat(data["creation_date"]),
        }
        if kind == Task.KIND:
            # « destination » n'existe pas dans les fichiers écrits par
            # les premières versions : sa valeur par défaut est None.
            return Task(
                status=TaskStatus[data["status"]],
                destination=data.get("destination"),
                **common,
            )
        if kind == Event.KIND:
            event_time = None
            if data["event_time"] is not None:
                event_time = time.fromisoformat(data["event_time"])
            return Event(event_time=event_time, **common)
        if kind == Note.KIND:
            return Note(**common)
    except (KeyError, TypeError, ValueError, BujoError) as error:
        raise StorageError(f"Entrée invalide : {error!r}") from error
    raise StorageError(f"Type d'entrée inconnu : {kind!r}")


def journal_from_dict(data: dict[str, Any]) -> BulletJournal:
    """Reconstruit un journal à partir de son dictionnaire.

    Args:
        data: dictionnaire produit par :func:`journal_to_dict`.

    Returns:
        Le journal reconstruit.

    Raises:
        StorageError: si la structure ou une entrée est invalide.
    """
    journal = BulletJournal()
    try:
        if data["version"] != FORMAT_VERSION:
            raise StorageError(
                f"Version de fichier non gérée : {data['version']!r}"
            )
        for day, entries in data["daily_logs"].items():
            log = journal.get_or_create_daily_log(date.fromisoformat(day))
            for item in entries:
                log.add_entry(entry_from_dict(item))
        for key, entries in data["monthly_logs"].items():
            year, month = key.split("-")
            monthly = journal.get_or_create_monthly_log(int(year), int(month))
            for item in entries:
                monthly.add_entry(entry_from_dict(item))
        for item in data["future_log"]:
            journal.future_log.add_entry(entry_from_dict(item))
        for name, entries in data["collections"].items():
            collection = journal.get_or_create_collection(name)
            for item in entries:
                collection.add_entry(entry_from_dict(item))
    except StorageError:
        raise
    except (AttributeError, KeyError, TypeError, ValueError,
            BujoError) as error:
        raise StorageError(f"Journal invalide : {error!r}") from error
    return journal


def save_journal(journal: BulletJournal, path: str | Path) -> None:
    """Sauvegarde un journal dans un fichier JSON.

    L'écriture se fait dans un fichier temporaire, qui remplace ensuite
    l'ancien fichier en une seule opération : si le programme s'arrête en
    cours d'écriture, la sauvegarde précédente reste intacte.

    Args:
        journal: journal à sauvegarder.
        path: chemin du fichier. Les dossiers manquants sont créés.

    Raises:
        StorageError: si le fichier ne peut pas être écrit.
    """
    path = Path(path)
    temp_path = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(
                journal_to_dict(journal), file, ensure_ascii=False, indent=2
            )
        os.replace(temp_path, path)
    except OSError as error:
        logger.error("Sauvegarde impossible dans %s : %s", path, error)
        raise StorageError(
            f"Sauvegarde impossible dans {path}."
        ) from error
    logger.info("Journal sauvegardé dans %s", path)


def load_journal(path: str | Path) -> BulletJournal:
    """Recharge un journal depuis un fichier JSON.

    Args:
        path: chemin du fichier.

    Returns:
        Le journal rechargé.

    Raises:
        StorageError: si le fichier est absent, illisible, n'est pas du
            JSON valide ou ne décrit pas un journal.
    """
    path = Path(path)
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        journal = journal_from_dict(data)
    except (OSError, ValueError) as error:
        # json.JSONDecodeError hérite de ValueError.
        logger.error("Chargement impossible depuis %s : %s", path, error)
        raise StorageError(
            f"Chargement impossible depuis {path}."
        ) from error
    except StorageError as error:
        logger.error("Fichier %s invalide : %s", path, error)
        raise
    # Le journal est relu à chaque page affichée : ce message reste au
    # niveau DEBUG pour ne pas noyer les vraies actions.
    logger.debug("Journal chargé depuis %s", path)
    return journal
