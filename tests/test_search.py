"""Tests de la recherche d'entrées."""

from datetime import date

import pytest

from bujo import Event, Note, Signifier, Task, TaskStatus, search

from .conftest import DAY, NEXT_DAY


@pytest.fixture
def journal(filled_journal):
    """Complète le journal de base avec d'autres pages."""
    done = filled_journal.add_task("Acheter du pain", "Boulangerie", NEXT_DAY)
    filled_journal.complete_task(done.id)
    filled_journal.add_monthly_entry(
        Task("Payer le loyer", "", date(2026, 12, 1), Signifier.PRIORITY)
    )
    filled_journal.create_collection("Lecture")
    filled_journal.add_to_collection(
        "Lecture", Note("Dune", "Frank Herbert", date(2026, 10, 2))
    )
    return filled_journal


def names(entries):
    """Retourne les noms d'une liste d'entrées."""
    return [entry.name for entry in entries]


def test_search_without_criteria_returns_everything_sorted(journal):
    """Sans critère, tout est rendu, trié par date."""
    assert names(search(journal)) == [
        "Dune",
        "Finir l'exercice 4",
        "Réunion projet",
        "Idée architecture",
        "Acheter du pain",
        "Payer le loyer",
    ]


@pytest.mark.parametrize(
    ("entry_type", "expected"),
    [
        (Task, ["Finir l'exercice 4", "Acheter du pain", "Payer le loyer"]),
        (Event, ["Réunion projet"]),
        (Note, ["Dune", "Idée architecture"]),
    ],
)
def test_search_by_type(journal, entry_type, expected):
    """La recherche filtre par type d'entrée."""
    assert names(search(journal, entry_type=entry_type)) == expected


def test_search_by_signifier(journal):
    """La recherche filtre par signifiant."""
    assert names(search(journal, signifier=Signifier.PRIORITY)) == [
        "Finir l'exercice 4", "Payer le loyer",
    ]
    assert names(search(journal, signifier=Signifier.INSPIRATION)) == [
        "Idée architecture",
    ]


def test_search_by_status_keeps_only_tasks(journal):
    """Le critère d'état ne retient que des tâches."""
    assert names(search(journal, status=TaskStatus.DONE)) == [
        "Acheter du pain",
    ]
    assert len(search(journal, status=TaskStatus.TODO)) == 2


def test_search_by_period_is_inclusive(journal):
    """Les bornes de la période sont incluses."""
    assert names(search(journal, start=DAY, end=NEXT_DAY)) == [
        "Finir l'exercice 4",
        "Réunion projet",
        "Idée architecture",
        "Acheter du pain",
    ]
    assert names(search(journal, end=date(2026, 10, 31))) == ["Dune"]
    assert names(search(journal, start=date(2026, 12, 1))) == [
        "Payer le loyer",
    ]


def test_search_by_keyword_ignores_case_and_reads_description(journal):
    """Le mot-clé est cherché dans le nom et la description."""
    assert names(search(journal, keyword="PAIN")) == ["Acheter du pain"]
    assert names(search(journal, keyword="herbert")) == ["Dune"]
    assert search(journal, keyword="introuvable") == []


def test_search_combines_criteria(journal):
    """Tous les critères renseignés doivent être satisfaits."""
    found = search(
        journal,
        entry_type=Task,
        signifier=Signifier.PRIORITY,
        status=TaskStatus.TODO,
        start=DAY,
        end=DAY,
        keyword="exercice",
    )
    assert names(found) == ["Finir l'exercice 4"]
    assert search(journal, entry_type=Note, status=TaskStatus.TODO) == []
