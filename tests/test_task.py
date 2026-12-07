"""Tests du cycle de vie d'une tâche."""

import pytest

from bujo import InvalidStateTransitionError, Signifier, Task, TaskStatus

from .conftest import DAY, NEXT_DAY

ACTIONS = ["complete", "cancel", "migrate", "schedule"]


@pytest.fixture
def task() -> Task:
    """Retourne une tâche à faire."""
    return Task("Réviser", "Chapitre 3", DAY, Signifier.PRIORITY)


def test_new_task_is_todo(task):
    """Une tâche neuve est à faire."""
    assert task.status == TaskStatus.TODO
    assert task.format_entry() == "• Réviser"


@pytest.mark.parametrize(
    ("method", "status", "text"),
    [
        ("complete", TaskStatus.DONE, "× Réviser"),
        ("migrate", TaskStatus.MIGRATED, "> Réviser"),
        ("schedule", TaskStatus.SCHEDULED, "< Réviser"),
        ("cancel", TaskStatus.CANCELLED, "• ~~Réviser~~"),
    ],
)
def test_transitions_from_todo(task, method, status, text):
    """Depuis l'état à faire, les quatre transitions sont permises."""
    getattr(task, method)()
    assert task.status == status
    assert task.format_entry() == text


@pytest.mark.parametrize("first", ["complete", "cancel"])
def test_done_or_cancelled_task_can_be_reopened(task, first):
    """Une tâche terminée ou abandonnée peut être remise à faire."""
    getattr(task, first)()
    task.reopen()
    assert task.status == TaskStatus.TODO


@pytest.mark.parametrize("first", ACTIONS)
@pytest.mark.parametrize("second", ACTIONS)
def test_closed_task_refuses_other_transitions(task, first, second):
    """Une tâche qui n'est plus à faire refuse ces quatre transitions."""
    getattr(task, first)()
    status = task.status
    with pytest.raises(InvalidStateTransitionError):
        getattr(task, second)()
    assert task.status == status


@pytest.mark.parametrize("first", ["migrate", "schedule"])
def test_migrated_or_scheduled_task_is_final(task, first):
    """Une tâche migrée ou planifiée ne peut pas être rouverte."""
    getattr(task, first)()
    with pytest.raises(InvalidStateTransitionError):
        task.reopen()


def test_todo_task_cannot_be_reopened(task):
    """Rouvrir une tâche déjà à faire n'a pas de sens."""
    with pytest.raises(InvalidStateTransitionError):
        task.reopen()


def test_status_is_read_only(task):
    """L'état ne se modifie que par les méthodes de transition."""
    with pytest.raises(AttributeError):
        task.status = TaskStatus.DONE


def test_duplicate_creates_a_fresh_todo_copy(task):
    """La copie reprend le contenu mais pas l'identifiant ni l'état."""
    task.complete()
    copy = task.duplicate(NEXT_DAY)
    assert copy.id != task.id
    assert copy.name == task.name
    assert copy.description == task.description
    assert copy.signifier == task.signifier
    assert copy.log_date == NEXT_DAY
    assert copy.status == TaskStatus.TODO


def test_to_dict_contains_status(task):
    """Le dictionnaire d'une tâche contient son état."""
    task.complete()
    assert task.to_dict()["status"] == "DONE"
    assert task.to_dict()["type"] == "task"
