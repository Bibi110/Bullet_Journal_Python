"""Tests de la saisie rapide (syntaxe du rapid logging)."""

from datetime import time

import pytest

from bujo import Signifier, parse_quick_entry


@pytest.mark.parametrize(
    ("text", "kind", "signifier", "event_time", "name"),
    [
        ("Réviser", None, None, None, "Réviser"),
        ("  Réviser  ", None, None, None, "Réviser"),
        ("• Réviser", "task", None, None, "Réviser"),
        (". Réviser", "task", None, None, "Réviser"),
        ("- Idée de projet", "note", None, None, "Idée de projet"),
        ("– Idée de projet", "note", None, None, "Idée de projet"),
        ("o Réunion", "event", None, None, "Réunion"),
        ("O Réunion", "event", None, None, "Réunion"),
        ("○ Réunion", "event", None, None, "Réunion"),
        ("o 14:30 Réunion", "event", None, time(14, 30), "Réunion"),
        ("o 9h05 Cours", "event", None, time(9, 5), "Cours"),
        ("* Rendre le TP", None, Signifier.PRIORITY, None, "Rendre le TP"),
        ("! - Un dict", "note", Signifier.INSPIRATION, None, "Un dict"),
        ("* o 8:00 Partiel", "event", Signifier.PRIORITY, time(8, 0),
         "Partiel"),
    ],
)
def test_prefixes_are_recognised(text, kind, signifier, event_time, name):
    """Signifiant, symbole et heure sont lus en tête du texte."""
    quick = parse_quick_entry(text)
    assert quick.kind == kind
    assert quick.signifier == signifier
    assert quick.event_time == event_time
    assert quick.name == name


@pytest.mark.parametrize(
    "text", ["-5 °C dehors", "*important*", "!!!", "orange", "o"]
)
def test_prefix_needs_a_space(text):
    """Sans espace après lui, un caractère n'est pas un préfixe."""
    quick = parse_quick_entry(text)
    assert quick.kind is None
    assert quick.signifier is None
    assert quick.name == text


def test_time_is_only_read_for_events():
    """Une heure en tête d'une tâche reste dans son nom."""
    assert parse_quick_entry("14:30 Appeler").name == "14:30 Appeler"
    assert parse_quick_entry("- 14:30 note").name == "14:30 note"


def test_impossible_time_stays_in_the_name():
    """Une heure impossible n'est pas interprétée."""
    quick = parse_quick_entry("o 25:00 Fête")
    assert quick.event_time is None
    assert quick.name == "25:00 Fête"


def test_prefixes_only_leave_an_empty_name():
    """Une saisie faite seulement de préfixes donne un nom vide."""
    assert parse_quick_entry("* o 14:30 ").name == ""
