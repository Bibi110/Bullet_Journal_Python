"""Données partagées par les tests."""

import logging
from datetime import date, time

import pytest

from bujo import BulletJournal, Signifier

DAY = date(2026, 11, 24)
NEXT_DAY = date(2026, 11, 25)


@pytest.fixture
def journal() -> BulletJournal:
    """Retourne un journal vide."""
    return BulletJournal()


@pytest.fixture
def filled_journal() -> BulletJournal:
    """Retourne un journal contenant une entrée de chaque type."""
    journal = BulletJournal()
    journal.add_task(
        "Finir l'exercice 4", "Tester les entrées", DAY, Signifier.PRIORITY
    )
    journal.add_event(
        "Réunion projet", "Point d'avancement", DAY, time(14, 30)
    )
    journal.add_note("Idée architecture", "", DAY, Signifier.INSPIRATION)
    return journal


@pytest.fixture(autouse=True)
def close_log_files():
    """Referme les fichiers de log ouverts par un test."""
    yield
    logger = logging.getLogger("bujo")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
