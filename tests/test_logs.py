"""Tests des logs : Daily Log, Monthly Log, Future Log et collection."""

from datetime import date, datetime

import pytest

from bujo import (
    Collection,
    DailyLog,
    EmptyNameError,
    EntryNotFoundError,
    Event,
    FutureLog,
    InvalidDateError,
    Log,
    MonthlyLog,
    Note,
    Task,
)
from bujo.journal.monthly_log import next_month

from .conftest import DAY, NEXT_DAY


def test_log_is_abstract():
    """La classe de base des logs ne peut pas être instanciée."""
    with pytest.raises(TypeError):
        Log()


def test_daily_log_add_and_get():
    """Une entrée ajoutée se retrouve par son identifiant."""
    log = DailyLog(DAY)
    task = Task("Courses", "", DAY)
    log.add_entry(task)
    assert log.get_entry(task.id) is task
    assert log.has_entry(task.id)
    assert len(log) == 1
    assert log.log_date == DAY
    assert log.title == "Journal du 24/11/2026"


def test_daily_log_rejects_other_dates():
    """Un Daily Log refuse une entrée datée d'un autre jour."""
    log = DailyLog(DAY)
    with pytest.raises(InvalidDateError):
        log.add_entry(Task("Courses", "", NEXT_DAY))
    assert len(log) == 0


@pytest.mark.parametrize(
    "bad_date", ["2026-11-24", datetime(2026, 11, 24, 8, 0), None]
)
def test_daily_log_rejects_invalid_date(bad_date):
    """La date d'un Daily Log doit être un objet date."""
    with pytest.raises(InvalidDateError):
        DailyLog(bad_date)


def test_get_unknown_entry():
    """Demander une entrée absente lève une erreur."""
    with pytest.raises(EntryNotFoundError):
        DailyLog(DAY).get_entry("inconnu")


def test_remove_entry():
    """Une entrée retirée n'est plus dans le log."""
    log = DailyLog(DAY)
    task = Task("Courses", "", DAY)
    log.add_entry(task)
    assert log.remove_entry(task.id) is task
    assert not log.has_entry(task.id)


def test_remove_unknown_entry():
    """Retirer une entrée absente lève une erreur."""
    with pytest.raises(EntryNotFoundError):
        DailyLog(DAY).remove_entry("inconnu")


def test_entries_are_filtered_by_type():
    """Le log sait séparer tâches, événements et notes."""
    log = DailyLog(DAY)
    todo = Task("À faire", "", DAY)
    done = Task("Faite", "", DAY)
    done.complete()
    event = Event("Réunion", "", DAY)
    note = Note("Idée", "", DAY)
    for entry in (todo, done, event, note):
        log.add_entry(entry)
    assert log.entries == [todo, done, event, note]
    assert log.get_tasks() == [todo, done]
    assert log.get_todo_tasks() == [todo]
    assert log.get_events() == [event]
    assert log.get_notes() == [note]


def test_entries_returns_a_copy():
    """Modifier la liste retournée ne modifie pas le log."""
    log = DailyLog(DAY)
    log.add_entry(Task("Courses", "", DAY))
    log.entries.clear()
    assert len(log) == 1


def test_monthly_log_accepts_only_its_month():
    """Un Monthly Log refuse une entrée d'un autre mois."""
    log = MonthlyLog(2026, 11)
    log.add_entry(Task("Impôts", "", date(2026, 11, 1)))
    log.add_entry(Task("Loyer", "", date(2026, 11, 30)))
    with pytest.raises(InvalidDateError):
        log.add_entry(Task("Cadeaux", "", date(2026, 12, 1)))
    with pytest.raises(InvalidDateError):
        log.add_entry(Task("Ancien", "", date(2025, 11, 1)))
    assert len(log) == 2
    assert (log.year, log.month) == (2026, 11)
    assert log.title == "Novembre 2026"


@pytest.mark.parametrize(
    ("year", "month"), [(2026, 0), (2026, 13), (0, 5), ("2026", 5)]
)
def test_monthly_log_rejects_invalid_month(year, month):
    """Un mois inexistant est refusé."""
    with pytest.raises(InvalidDateError):
        MonthlyLog(year, month)


def test_next_month():
    """Le mois suivant décembre est janvier de l'année suivante."""
    assert next_month(2026, 11) == (2026, 12)
    assert next_month(2026, 12) == (2027, 1)


def test_future_log_groups_by_month():
    """Le Future Log retrouve ses entrées mois par mois."""
    log = FutureLog()
    january = Task("Bilan", "", date(2027, 1, 1))
    march = Event("Salon", "", date(2027, 3, 12))
    log.add_entry(march)
    log.add_entry(january)
    assert log.title == "Future Log"
    assert log.months() == [(2027, 1), (2027, 3)]
    assert log.entries_for_month(2027, 1) == [january]
    assert log.entries_for_month(2027, 2) == []


def test_collection_accepts_any_date():
    """Une collection range par sujet, pas par date."""
    collection = Collection("  Lecture ")
    collection.add_entry(Note("Dune", "", DAY))
    collection.add_entry(Note("Fondation", "", date(2020, 1, 1)))
    assert collection.name == "Lecture"
    assert collection.title == "Lecture"
    assert len(collection) == 2


@pytest.mark.parametrize("name", ["", "  ", None])
def test_collection_needs_a_name(name):
    """Une collection sans nom est refusée."""
    with pytest.raises(EmptyNameError):
        Collection(name)


def test_replace_entry_keeps_position():
    """Remplacer une entrée garde sa place ; une entrée absente est refusée."""
    log = DailyLog(DAY)
    first, second = Task("A", "", DAY), Task("B", "", DAY)
    log.add_entry(first)
    log.add_entry(second)
    replacement = Note("A bis", "", DAY, entry_id=first.id)
    assert log.replace_entry(replacement) is first
    assert log.entries == [replacement, second]
    with pytest.raises(EntryNotFoundError):
        log.replace_entry(Note("Absente", "", DAY))
