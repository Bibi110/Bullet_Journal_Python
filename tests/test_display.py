"""Tests de l'affichage texte et de l'export Markdown."""

from datetime import date

import pytest

from bujo import (
    DailyLog,
    InvalidDateError,
    StorageError,
    Task,
    export_markdown,
    log_to_markdown,
    month_to_markdown,
    render_log,
)
from bujo.display import LEGEND

from .conftest import DAY


def test_render_log_uses_rapid_logging_symbols(filled_journal):
    """Chaque entrée est affichée avec son symbole et son signifiant."""
    text = render_log(filled_journal.get_daily_log(DAY))
    assert text.splitlines() == [
        "Journal du 24/11/2026",
        "=====================",
        "* • Finir l'exercice 4",
        "○ 14:30 Réunion projet",
        "! – Idée architecture",
    ]


def test_render_log_shows_every_task_state(journal):
    """Les cinq états d'une tâche ont chacun leur affichage."""
    names = ["todo", "done", "migrated", "scheduled", "cancelled"]
    tasks = {name: journal.add_task(name, "", DAY) for name in names}
    tasks["done"].complete()
    tasks["migrated"].migrate()
    tasks["scheduled"].schedule()
    tasks["cancelled"].cancel()
    assert render_log(journal.get_daily_log(DAY)).splitlines()[2:] == [
        "• todo", "× done", "> migrated", "< scheduled", "• ~~cancelled~~",
    ]


def test_render_empty_log():
    """Un log vide le signale."""
    assert render_log(DailyLog(DAY)).endswith("(aucune entrée)")


def test_legend_mentions_every_symbol():
    """La légende cite tous les symboles."""
    for symbol in "•×><○–*!":
        assert symbol in LEGEND


def test_log_to_markdown(filled_journal):
    """Le Markdown contient un titre et une liste, astérisque échappé."""
    text = log_to_markdown(filled_journal.get_daily_log(DAY))
    assert text.splitlines() == [
        "# Journal du 24/11/2026",
        "",
        "- \\* • Finir l'exercice 4 : Tester les entrées",
        "- ○ 14:30 Réunion projet : Point d'avancement",
        "- ! – Idée architecture",
    ]


def test_empty_log_to_markdown():
    """Un log vide le signale dans le Markdown."""
    assert "*Aucune entrée.*" in log_to_markdown(DailyLog(DAY))


def test_month_to_markdown(filled_journal):
    """L'export d'un mois réunit le Monthly Log et les Daily Logs."""
    filled_journal.add_monthly_entry(Task("Impôts", "", date(2026, 11, 1)))
    filled_journal.add_task("Décembre", "", date(2026, 12, 1))
    text = month_to_markdown(filled_journal, 2026, 11)
    assert text.startswith("# Novembre 2026\n")
    assert "## Tâches et événements du mois" in text
    assert "- • Impôts" in text
    assert "## Journal du 24/11/2026" in text
    assert "Décembre" not in text


def test_month_to_markdown_invalid_month(journal):
    """Un mois inexistant est refusé."""
    with pytest.raises(InvalidDateError):
        month_to_markdown(journal, 2026, 13)


def test_export_markdown_writes_the_file(tmp_path):
    """Le texte est écrit tel quel, en UTF-8."""
    path = tmp_path / "exports" / "jour.md"
    export_markdown("# Événements\n", path)
    assert path.read_text(encoding="utf-8") == "# Événements\n"


def test_export_markdown_in_unwritable_place(tmp_path):
    """Une écriture impossible lève une erreur de stockage."""
    blocker = tmp_path / "fichier"
    blocker.write_text("x", encoding="utf-8")
    with pytest.raises(StorageError):
        export_markdown("# Titre\n", blocker / "jour.md")
