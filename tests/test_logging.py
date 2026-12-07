"""Tests de la configuration des fichiers de log."""

import logging

import pytest

from bujo import BulletJournal, EntryNotFoundError, setup_logging

from .conftest import DAY


@pytest.fixture
def log_dir(tmp_path):
    """Configure les logs dans un dossier temporaire."""
    directory = tmp_path / "logs"
    setup_logging(directory)
    return directory


def flush():
    """Force l'écriture des messages en attente."""
    for handler in logging.getLogger("bujo").handlers:
        handler.flush()


def test_two_files_are_created(log_dir):
    """Un fichier de debug et un fichier d'erreurs sont créés."""
    assert (log_dir / "debug.log").exists()
    assert (log_dir / "errors.log").exists()


def test_actions_go_to_debug_file_only(log_dir):
    """Une action normale n'est écrite que dans le fichier de debug."""
    BulletJournal().add_task("Courses", "", DAY)
    flush()
    assert "Courses" in (log_dir / "debug.log").read_text(encoding="utf-8")
    assert (log_dir / "errors.log").read_text(encoding="utf-8") == ""


def test_errors_go_to_both_files(log_dir):
    """Une erreur est écrite dans les deux fichiers."""
    with pytest.raises(EntryNotFoundError):
        BulletJournal().complete_task("inconnu")
    flush()
    errors = (log_dir / "errors.log").read_text(encoding="utf-8")
    assert "ERROR" in errors
    assert "inconnu" in errors
    assert "inconnu" in (log_dir / "debug.log").read_text(encoding="utf-8")


def test_setup_twice_does_not_duplicate_messages(log_dir):
    """Reconfigurer les logs ne double pas les gestionnaires."""
    setup_logging(log_dir)
    assert len(logging.getLogger("bujo").handlers) == 2


def test_loading_a_journal_is_not_logged_as_user_actions(log_dir, tmp_path):
    """Recharger un journal n'écrit pas de fausses actions au niveau INFO."""
    from bujo import load_journal, save_journal

    journal = BulletJournal()
    journal.create_collection("Lecture")
    path = tmp_path / "journal.json"
    save_journal(journal, path)
    flush()
    before = (log_dir / "debug.log").read_text(encoding="utf-8")
    load_journal(path)
    flush()
    added = (log_dir / "debug.log").read_text(encoding="utf-8")[len(before):]
    assert "INFO" not in added
    assert "Collection rechargée : Lecture" in added
