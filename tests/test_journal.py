"""Tests du journal : ajout, suppression, cycle de vie, collections."""

from datetime import date, time

import pytest

from bujo import (
    BujoError,
    EmptyNameError,
    EntryNotFoundError,
    Event,
    InvalidDateError,
    InvalidStateTransitionError,
    LogNotFoundError,
    Note,
    Signifier,
    Task,
    TaskStatus,
)

from .conftest import DAY, NEXT_DAY


def test_add_task_goes_to_today_by_default(journal):
    """Sans date, la tâche rejoint le journal du jour."""
    task = journal.add_task("Courses", "Pain et lait")
    log = journal.get_daily_log(date.today())
    assert log.get_entry(task.id) is task
    assert task.description == "Pain et lait"


def test_add_the_three_entry_types(journal):
    """Le journal crée tâches, événements et notes."""
    task = journal.add_task("Réviser", "", DAY, Signifier.PRIORITY)
    event = journal.add_event("Réunion", "", DAY, time(14, 30))
    note = journal.add_note("Idée", "", DAY)
    assert isinstance(task, Task)
    assert isinstance(event, Event)
    assert isinstance(note, Note)
    assert journal.get_daily_log(DAY).entries == [task, event, note]


def test_add_task_with_empty_name(journal):
    """Un nom vide est refusé et rien n'est ajouté."""
    with pytest.raises(EmptyNameError):
        journal.add_task("  ", "", DAY)
    assert journal.daily_logs == []


def test_get_daily_log_unknown(journal):
    """Demander un Daily Log inexistant lève une erreur."""
    with pytest.raises(LogNotFoundError):
        journal.get_daily_log(DAY)


def test_get_or_create_daily_log_is_stable(journal):
    """Le même jour renvoie toujours le même Daily Log."""
    first = journal.get_or_create_daily_log(DAY)
    assert journal.get_or_create_daily_log(DAY) is first


def test_daily_logs_are_sorted(journal):
    """Les Daily Logs sont rendus par ordre de date."""
    journal.add_task("B", "", NEXT_DAY)
    journal.add_task("A", "", DAY)
    assert [log.log_date for log in journal.daily_logs] == [DAY, NEXT_DAY]
    assert len(journal.get_daily_logs_of_month(2026, 11)) == 2
    assert journal.get_daily_logs_of_month(2026, 12) == []


def test_complete_task(journal):
    """Terminer une tâche la retire des tâches en cours."""
    task = journal.add_task("Courses", "", DAY)
    journal.complete_task(task.id)
    assert task.status == TaskStatus.DONE
    assert journal.get_todo_tasks() == []


def test_cancel_and_reopen_task(journal):
    """Une tâche abandonnée peut être remise à faire."""
    task = journal.add_task("Courses", "", DAY)
    journal.cancel_task(task.id)
    assert task.status == TaskStatus.CANCELLED
    journal.reopen_task(task.id)
    assert task.status == TaskStatus.TODO


def test_complete_cancelled_task_is_forbidden(journal):
    """Terminer une tâche abandonnée est interdit."""
    task = journal.add_task("Courses", "", DAY)
    journal.cancel_task(task.id)
    with pytest.raises(InvalidStateTransitionError):
        journal.complete_task(task.id)


def test_complete_unknown_task(journal):
    """Terminer une tâche inexistante lève une erreur."""
    with pytest.raises(EntryNotFoundError):
        journal.complete_task("inconnu")


@pytest.mark.parametrize(
    "action", ["complete_task", "cancel_task", "reopen_task"]
)
def test_note_has_no_state(journal, action):
    """Une note ne peut pas changer d'état."""
    note = journal.add_note("Idée", "", DAY)
    with pytest.raises(InvalidStateTransitionError):
        getattr(journal, action)(note.id)


def test_remove_entry(journal):
    """Une entrée supprimée disparaît du journal."""
    task = journal.add_task("Courses", "", DAY)
    assert journal.remove_entry(task.id) is task
    with pytest.raises(EntryNotFoundError):
        journal.find_entry(task.id)


def test_remove_unknown_entry(journal):
    """Supprimer une entrée inexistante lève une erreur."""
    with pytest.raises(EntryNotFoundError):
        journal.remove_entry("inconnu")


def test_get_todo_tasks(journal):
    """Les tâches en cours se listent pour un jour ou pour tout le journal."""
    first = journal.add_task("A", "", DAY)
    second = journal.add_task("B", "", NEXT_DAY)
    done = journal.add_task("C", "", DAY)
    journal.complete_task(done.id)
    assert journal.get_todo_tasks() == [first, second]
    assert journal.get_todo_tasks(DAY) == [first]
    assert journal.get_todo_tasks(date(2030, 1, 1)) == []


def test_find_by_name_returns_all_homonyms(journal):
    """La recherche par nom rend toutes les entrées homonymes."""
    first = journal.add_task("Courses", "", DAY)
    second = journal.add_task("courses", "", NEXT_DAY)
    journal.add_task("Ménage", "", DAY)
    assert journal.find_by_name(" COURSES ") == [first, second]
    assert journal.find_by_name("Absent") == []


def test_monthly_entries(journal):
    """Une entrée du mois rejoint le Monthly Log de sa date."""
    task = Task("Impôts", "", date(2026, 11, 1))
    journal.add_monthly_entry(task)
    assert journal.get_monthly_log(2026, 11).get_entry(task.id) is task
    assert journal.find_entry(task.id) is task
    assert len(journal.monthly_logs) == 1


def test_get_monthly_log_unknown(journal):
    """Demander un Monthly Log inexistant lève une erreur."""
    with pytest.raises(LogNotFoundError):
        journal.get_monthly_log(2026, 11)


def test_collections(journal):
    """Une collection se crée, se remplit et se supprime."""
    collection = journal.create_collection("Lecture")
    assert journal.create_collection("Lecture") is collection
    note = Note("Dune", "", DAY)
    journal.add_to_collection("Lecture", note)
    assert journal.get_collection("Lecture").entries == [note]
    assert journal.find_log_of(note.id) is collection
    assert journal.collections == [collection]
    journal.remove_collection("Lecture")
    assert journal.collections == []


@pytest.mark.parametrize("action", ["get_collection", "remove_collection"])
def test_unknown_collection(journal, action):
    """Une collection inexistante lève une erreur."""
    with pytest.raises(LogNotFoundError):
        getattr(journal, action)("Absente")


def test_add_to_unknown_collection(journal):
    """Ajouter à une collection inexistante lève une erreur."""
    with pytest.raises(LogNotFoundError):
        journal.add_to_collection("Absente", Note("Dune", "", DAY))


def test_index_lists_every_page(journal):
    """L'index cite le Future Log, les mois, les jours et les collections."""
    journal.add_task("Courses", "", DAY)
    journal.add_monthly_entry(Task("Impôts", "", date(2026, 11, 1)))
    journal.create_collection("Lecture")
    lines = journal.index()
    assert [(line.kind, line.key, line.entry_count) for line in lines] == [
        ("future", "future", 0),
        ("monthly", "2026-11", 1),
        ("daily", "2026-11-24", 1),
        ("collection", "Lecture", 0),
    ]
    assert lines[1].title == "Novembre 2026"


def test_edit_entry_changes_only_given_fields(journal):
    """Modifier une entrée ne touche que les champs donnés."""
    task = journal.add_task("Réviser", "Chapitre 3", DAY)
    identifier = task.id
    journal.edit_entry(task.id, name="  Réviser le TP ")
    assert (task.name, task.description) == ("Réviser le TP", "Chapitre 3")
    journal.edit_entry(task.id, description=" Chapitre 4 ",
                       signifier=Signifier.PRIORITY)
    assert task.description == "Chapitre 4"
    assert task.signifier == Signifier.PRIORITY
    assert task.id == identifier
    assert task.status == TaskStatus.TODO


def test_edit_entry_keeps_state_of_a_done_task(journal):
    """Modifier une tâche terminée ne la rouvre pas."""
    task = journal.add_task("Réviser", "", DAY)
    journal.complete_task(task.id)
    journal.edit_entry(task.id, name="Réviser le TP")
    assert task.status == TaskStatus.DONE


def test_edit_event_time(journal):
    """L'heure d'un événement se change ou se retire."""
    event = journal.add_event("Réunion", "", DAY, time(14, 30))
    journal.edit_entry(event.id, event_time=time(16, 0))
    assert event.event_time == time(16, 0)
    journal.edit_entry(event.id, event_time=None)
    assert event.event_time is None
    journal.edit_entry(event.id, name="Réunion d'équipe")
    assert event.event_time is None


@pytest.mark.parametrize("bad_time", [time(9, 0), "09:00"])
def test_edit_time_refused(journal, bad_time):
    """Une heure sur une tâche, ou une heure mal formée, est refusée."""
    task = journal.add_task("Réviser", "", DAY)
    event = journal.add_event("Réunion", "", DAY)
    target = task if isinstance(bad_time, time) else event
    with pytest.raises(InvalidDateError):
        journal.edit_entry(target.id, event_time=bad_time)


def test_edit_with_empty_name_changes_nothing(journal):
    """Un nom vide est refusé et l'entrée reste intacte."""
    note = journal.add_note("Idée", "Détail", DAY)
    with pytest.raises(EmptyNameError):
        journal.edit_entry(note.id, name="  ", description="Autre")
    assert (note.name, note.description) == ("Idée", "Détail")


def test_edit_unknown_entry(journal):
    """Modifier une entrée inexistante lève une erreur."""
    with pytest.raises(EntryNotFoundError):
        journal.edit_entry("inconnu", name="X")


def test_change_type_keeps_identity_and_place(journal):
    """Changer de type garde l'identifiant, le contenu et la place."""
    first = journal.add_note("Idée", "Détail", DAY, Signifier.INSPIRATION)
    second = journal.add_task("Après", "", DAY)
    task = journal.change_type(first.id, "task")
    assert isinstance(task, Task)
    assert (task.id, task.name, task.description) == (
        first.id, "Idée", "Détail")
    assert task.signifier == Signifier.INSPIRATION
    assert task.creation_date == first.creation_date
    assert task.status == TaskStatus.TODO
    assert journal.get_daily_log(DAY).entries == [task, second]
    event = journal.change_type(first.id, "event")
    assert isinstance(event, Event) and event.event_time is None
    assert journal.change_type(first.id, "event") is event


def test_change_type_refused_for_closed_task(journal):
    """Une tâche qui n'est plus à faire garde son type."""
    task = journal.add_task("Faite", "", DAY)
    journal.complete_task(task.id)
    with pytest.raises(InvalidStateTransitionError):
        journal.change_type(task.id, "note")


def test_change_type_unknown(journal):
    """Un type inconnu ou une entrée inconnue sont refusés."""
    note = journal.add_note("Idée", "", DAY)
    with pytest.raises(BujoError):
        journal.change_type(note.id, "rappel")
    with pytest.raises(EntryNotFoundError):
        journal.change_type("inconnu", "task")
