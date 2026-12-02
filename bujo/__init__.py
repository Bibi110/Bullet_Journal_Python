"""Bibliothèque de Bullet Journal.

Les classes et fonctions les plus utiles sont importables directement
depuis le package :

    >>> from bujo import BulletJournal, Signifier
    >>> journal = BulletJournal()
    >>> task = journal.add_task("Réviser", signifier=Signifier.PRIORITY)
"""

from bujo.display import (
    export_markdown,
    log_to_markdown,
    month_to_markdown,
    render_log,
)
from bujo.exceptions import (
    BujoError,
    EmptyNameError,
    EntryNotFoundError,
    InvalidDateError,
    InvalidStateTransitionError,
    LogNotFoundError,
    StorageError,
)
from bujo.journal import (
    BulletJournal,
    Collection,
    DailyLog,
    FutureLog,
    IndexLine,
    Log,
    MonthlyLog,
)
from bujo.logging_config import setup_logging
from bujo.models import Entry, Event, Note, Signifier, Task, TaskStatus
from bujo.quick import QuickEntry, parse_quick_entry
from bujo.search import search
from bujo.storage import load_journal, save_journal

__version__ = "0.1.0"

__all__ = [
    "BujoError",
    "BulletJournal",
    "Collection",
    "DailyLog",
    "EmptyNameError",
    "Entry",
    "EntryNotFoundError",
    "Event",
    "FutureLog",
    "IndexLine",
    "InvalidDateError",
    "InvalidStateTransitionError",
    "Log",
    "LogNotFoundError",
    "MonthlyLog",
    "Note",
    "QuickEntry",
    "Signifier",
    "StorageError",
    "Task",
    "TaskStatus",
    "export_markdown",
    "load_journal",
    "log_to_markdown",
    "month_to_markdown",
    "parse_quick_entry",
    "render_log",
    "save_journal",
    "search",
    "setup_logging",
]
