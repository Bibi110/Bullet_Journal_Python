"""Tests des entrées : classe de base, événement et note."""

from datetime import date, datetime, time

import pytest

from bujo import (
    EmptyNameError,
    Entry,
    Event,
    InvalidDateError,
    Note,
    Signifier,
    Task,
)

from .conftest import DAY


def test_entry_is_abstract():
    """La classe de base ne peut pas être instanciée."""
    with pytest.raises(TypeError):
        Entry("Nom")


def test_entry_keeps_its_attributes():
    """Une entrée conserve les valeurs données à sa création."""
    note = Note("Idée", "Détail", DAY, Signifier.INSPIRATION)
    assert note.name == "Idée"
    assert note.description == "Détail"
    assert note.log_date == DAY
    assert note.signifier == Signifier.INSPIRATION
    assert isinstance(note.creation_date, datetime)


def test_entry_defaults_to_today():
    """Sans date, l'entrée appartient au journal du jour."""
    assert Note("Idée").log_date == date.today()


def test_entries_with_same_name_have_distinct_ids():
    """Deux entrées de même nom ont des identifiants différents."""
    assert Task("Courses", "", DAY).id != Task("Courses", "", DAY).id


@pytest.mark.parametrize("name", ["", "   ", "\t\n", None])
def test_empty_name_is_rejected(name):
    """Un nom vide ou fait d'espaces est refusé."""
    with pytest.raises(EmptyNameError):
        Task(name, "", DAY)


def test_name_cannot_be_emptied_afterwards():
    """Le nom reste validé après la création."""
    task = Task("Courses", "", DAY)
    with pytest.raises(EmptyNameError):
        task.name = " "
    assert task.name == "Courses"


def test_name_is_stripped():
    """Les espaces autour du nom sont retirés."""
    assert Task("  Courses  ", "", DAY).name == "Courses"


@pytest.mark.parametrize(
    "bad_date", ["2026-11-24", 20261124, datetime(2026, 11, 24, 10, 0)]
)
def test_invalid_log_date_is_rejected(bad_date):
    """La date du log doit être un objet date, pas un texte ni un instant."""
    with pytest.raises(InvalidDateError):
        Task("Courses", "", bad_date)


def test_id_and_dates_are_read_only():
    """L'identifiant et les dates ne se modifient pas de l'extérieur."""
    task = Task("Courses", "", DAY)
    with pytest.raises(AttributeError):
        task.id = "autre"
    with pytest.raises(AttributeError):
        task.log_date = date(2027, 1, 1)
    with pytest.raises(AttributeError):
        task.creation_date = datetime.now()


def test_event_with_time():
    """Un événement affiche son heure avant son nom."""
    event = Event("Réunion", "", DAY, time(14, 30))
    assert event.format_entry() == "○ 14:30 Réunion"


def test_event_without_time():
    """Un événement sans heure n'affiche que son nom."""
    assert Event("Anniversaire", "", DAY).format_entry() == "○ Anniversaire"


def test_event_rejects_invalid_time():
    """L'heure d'un événement doit être un objet time."""
    with pytest.raises(InvalidDateError):
        Event("Réunion", "", DAY, "14:30")


def test_note_format():
    """Une note est précédée d'un tiret."""
    assert Note("Idée", "", DAY).format_entry() == "– Idée"


def test_signifier_is_shown_first():
    """Le signifiant précède le symbole de l'entrée."""
    assert str(Task("Réviser", "", DAY, Signifier.PRIORITY)) == "* • Réviser"
    assert str(Note("Idée", "", DAY, Signifier.INSPIRATION)) == "! – Idée"
    assert str(Note("Idée", "", DAY)) == "– Idée"


def test_repr_mentions_class_and_name():
    """La représentation de débogage nomme la classe et l'entrée."""
    text = repr(Note("Idée", "", DAY))
    assert text.startswith("Note(")
    assert "Idée" in text


def test_to_dict_contents():
    """Le dictionnaire d'une entrée ne contient que des types simples."""
    event = Event("Réunion", "Détail", DAY, time(9, 5), Signifier.PRIORITY)
    data = event.to_dict()
    assert data["type"] == "event"
    assert data["id"] == event.id
    assert data["log_date"] == "2026-11-24"
    assert data["signifier"] == "PRIORITY"
    assert data["event_time"] == "09:05"
    assert Event("Fête", "", DAY).to_dict()["event_time"] is None
