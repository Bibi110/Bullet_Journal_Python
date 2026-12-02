"""Tests de la migration et de la planification des tâches."""

from datetime import date

import pytest

from bujo import (
    EntryNotFoundError,
    InvalidDateError,
    InvalidStateTransitionError,
    Signifier,
    Task,
    TaskStatus,
)

from .conftest import DAY, NEXT_DAY


def test_migrate_task_creates_a_copy(journal):
    """Migrer marque l'original et crée une copie à faire le jour visé."""
    task = journal.add_task("Réviser", "Chapitre 3", DAY, Signifier.PRIORITY)
    copy = journal.migrate_task(task.id, NEXT_DAY)

    assert task.status == TaskStatus.MIGRATED
    assert copy.status == TaskStatus.TODO
    assert copy.id != task.id
    assert (copy.name, copy.description) == ("Réviser", "Chapitre 3")
    assert copy.signifier == Signifier.PRIORITY
    assert journal.get_daily_log(NEXT_DAY).get_entry(copy.id) is copy
    assert journal.get_daily_log(DAY).get_entry(task.id) is task


@pytest.mark.parametrize("target", [DAY, date(2026, 11, 23), "2026-11-25"])
def test_migrate_task_needs_a_later_date(journal, target):
    """La date d'arrivée doit être postérieure ; sinon rien ne change."""
    task = journal.add_task("Réviser", "", DAY)
    with pytest.raises(InvalidDateError):
        journal.migrate_task(task.id, target)
    assert task.status == TaskStatus.TODO
    assert len(journal.daily_logs) == 1


def test_migrate_task_twice_is_forbidden(journal):
    """Une tâche déjà migrée ne peut pas l'être à nouveau."""
    task = journal.add_task("Réviser", "", DAY)
    journal.migrate_task(task.id, NEXT_DAY)
    with pytest.raises(InvalidStateTransitionError):
        journal.migrate_task(task.id, date(2026, 11, 26))


def test_migrate_done_task_is_forbidden(journal):
    """Une tâche terminée ne se migre pas."""
    task = journal.add_task("Réviser", "", DAY)
    journal.complete_task(task.id)
    with pytest.raises(InvalidStateTransitionError):
        journal.migrate_task(task.id, NEXT_DAY)


def test_migrate_note_is_forbidden(journal):
    """Migrer une note est une transition interdite."""
    note = journal.add_note("Idée", "", DAY)
    with pytest.raises(InvalidStateTransitionError):
        journal.migrate_task(note.id, NEXT_DAY)


def test_migrate_unknown_task(journal):
    """Migrer une tâche inexistante lève une erreur."""
    with pytest.raises(EntryNotFoundError):
        journal.migrate_task("inconnu", NEXT_DAY)


def test_migrated_copy_can_be_migrated_again(journal):
    """Une tâche réapparaît de jour en jour : la copie se migre aussi."""
    task = journal.add_task("Réviser", "", DAY)
    copy = journal.migrate_task(task.id, NEXT_DAY)
    second_copy = journal.migrate_task(copy.id, date(2026, 11, 26))
    assert copy.status == TaskStatus.MIGRATED
    assert second_copy.status == TaskStatus.TODO
    assert len({task.id, copy.id, second_copy.id}) == 3


def test_migrate_day_moves_only_todo_tasks(journal):
    """Seules les tâches en cours du jour sont migrées."""
    todo = journal.add_task("À faire", "", DAY)
    done = journal.add_task("Faite", "", DAY)
    journal.complete_task(done.id)
    journal.add_note("Idée", "", DAY)

    copies = journal.migrate_day(DAY, NEXT_DAY)

    assert [copy.name for copy in copies] == ["À faire"]
    assert todo.status == TaskStatus.MIGRATED
    assert done.status == TaskStatus.DONE
    assert journal.get_todo_tasks(DAY) == []
    assert journal.get_todo_tasks(NEXT_DAY) == copies


def test_migrate_day_without_tasks(journal):
    """Migrer un jour vide ne fait rien."""
    assert journal.migrate_day(DAY, NEXT_DAY) == []


def test_migrate_day_needs_a_later_date(journal):
    """Le jour d'arrivée doit suivre le jour de départ."""
    with pytest.raises(InvalidDateError):
        journal.migrate_day(NEXT_DAY, DAY)


def test_migrate_task_to_month(journal):
    """Une tâche peut être reportée au Monthly Log d'un mois ultérieur."""
    task = journal.add_task("Réviser", "", DAY)
    copy = journal.migrate_task_to_month(task.id, 2026, 12)
    assert task.status == TaskStatus.MIGRATED
    assert copy.log_date == date(2026, 12, 1)
    assert journal.get_monthly_log(2026, 12).get_entry(copy.id) is copy


@pytest.mark.parametrize(
    ("year", "month"), [(2026, 11), (2026, 10), (2025, 12), (2026, 13)]
)
def test_migrate_task_to_month_needs_a_later_month(journal, year, month):
    """Le mois d'arrivée doit exister et être postérieur."""
    task = journal.add_task("Réviser", "", DAY)
    with pytest.raises(InvalidDateError):
        journal.migrate_task_to_month(task.id, year, month)
    assert task.status == TaskStatus.TODO


def test_migrate_month(journal):
    """Fin de mois : les tâches en cours passent au mois suivant."""
    daily = journal.add_task("Du jour", "", DAY)
    monthly = Task("Du mois", "", date(2026, 11, 1))
    journal.add_monthly_entry(monthly)
    done = journal.add_task("Faite", "", DAY)
    journal.complete_task(done.id)
    other_month = journal.add_task("Octobre", "", date(2026, 10, 3))

    copies = journal.migrate_month(2026, 11)

    assert sorted(copy.name for copy in copies) == ["Du jour", "Du mois"]
    assert daily.status == TaskStatus.MIGRATED
    assert monthly.status == TaskStatus.MIGRATED
    assert done.status == TaskStatus.DONE
    assert other_month.status == TaskStatus.TODO
    assert journal.get_monthly_log(2026, 12).get_todo_tasks() == copies


def test_migrate_month_december_goes_to_january(journal):
    """Les tâches de décembre passent à janvier de l'année suivante."""
    journal.add_task("Bilan", "", date(2026, 12, 31))
    copies = journal.migrate_month(2026, 12)
    assert copies[0].log_date == date(2027, 1, 1)


def test_migrate_month_invalid(journal):
    """Un mois inexistant est refusé."""
    with pytest.raises(InvalidDateError):
        journal.migrate_month(2026, 13)


def test_schedule_task(journal):
    """Planifier marque l'original et crée une copie dans le Future Log."""
    task = journal.add_task("Réserver", "", DAY)
    copy = journal.schedule_task(task.id, 2027, 3)
    assert task.status == TaskStatus.SCHEDULED
    assert copy.status == TaskStatus.TODO
    assert copy.log_date == date(2027, 3, 1)
    assert journal.future_log.entries_for_month(2027, 3) == [copy]


def test_schedule_task_needs_a_later_month(journal):
    """Le mois visé doit être postérieur à celui de la tâche."""
    task = journal.add_task("Réserver", "", DAY)
    with pytest.raises(InvalidDateError):
        journal.schedule_task(task.id, 2026, 11)
    assert task.status == TaskStatus.TODO
    assert len(journal.future_log) == 0


def test_schedule_note_is_forbidden(journal):
    """Planifier une note est une transition interdite."""
    note = journal.add_note("Idée", "", DAY)
    with pytest.raises(InvalidStateTransitionError):
        journal.schedule_task(note.id, 2027, 1)


def test_pull_from_future_log(journal):
    """Quand le mois arrive, ses entrées rejoignent le Monthly Log."""
    task = journal.add_task("Réserver", "", DAY)
    march = journal.schedule_task(task.id, 2027, 3)
    april = Task("Déclarer", "", date(2027, 4, 1))
    journal.add_future_entry(april)

    moved = journal.pull_from_future_log(2027, 3)

    assert moved == [march]
    assert journal.get_monthly_log(2027, 3).entries == [march]
    assert journal.future_log.entries == [april]
    assert journal.pull_from_future_log(2027, 5) == []


def test_pull_from_future_log_invalid_month(journal):
    """Un mois inexistant est refusé."""
    with pytest.raises(InvalidDateError):
        journal.pull_from_future_log(2027, 0)


def test_pending_tasks_are_the_open_tasks_of_previous_days(journal):
    """Les tâches restées ouvertes sont celles des jours précédents."""
    old = journal.add_task("Ancienne", "", date(2026, 11, 20))
    done = journal.add_task("Faite", "", date(2026, 11, 21))
    journal.complete_task(done.id)
    yesterday = journal.add_task("Hier", "", DAY)
    journal.add_task("Aujourd'hui", "", NEXT_DAY)
    journal.add_monthly_entry(Task("Du mois", "", date(2026, 11, 1)))

    assert journal.get_pending_tasks(NEXT_DAY) == [old, yesterday]
    assert journal.get_pending_tasks(date(2026, 11, 20)) == []


def test_migrate_pending_brings_everything_to_the_day(journal):
    """Le rattrapage reporte toutes les tâches ouvertes au jour donné."""
    first = journal.add_task("A", "", date(2026, 11, 20))
    second = journal.add_task("B", "", DAY)

    copies = journal.migrate_pending(NEXT_DAY)

    assert [copy.name for copy in copies] == ["A", "B"]
    assert first.status == TaskStatus.MIGRATED
    assert second.status == TaskStatus.MIGRATED
    assert journal.get_pending_tasks(NEXT_DAY) == []
    assert journal.get_todo_tasks(NEXT_DAY) == copies


def test_destination_is_remembered(journal):
    """La tâche d'origine sait où elle a été reportée ou planifiée."""
    first = journal.add_task("A", "", DAY)
    second = journal.add_task("B", "", DAY)
    third = journal.add_task("C", "", DAY)
    journal.migrate_task(first.id, NEXT_DAY)
    journal.migrate_task_to_month(second.id, 2026, 12)
    journal.schedule_task(third.id, 2027, 3)
    assert first.destination == "2026-11-25"
    assert second.destination == "2026-12"
    assert third.destination == "2027-03"
    assert journal.add_task("D", "", DAY).destination is None


def test_future_overview_gathers_every_planned_entry(journal):
    """La vue du futur réunit Future Log, mois à venir et jours futurs."""
    in_future_log = Task("Inscription", "", date(2027, 1, 1))
    journal.add_future_entry(in_future_log)
    in_month_page = Task("Loyer", "", date(2027, 2, 1))
    journal.add_monthly_entry(in_month_page)
    on_future_day = journal.add_task("Rendre le TP", "", date(2027, 1, 14))
    journal.add_task("Ce mois-ci", "", date(2026, 11, 30))

    overview = journal.future_overview(DAY)

    assert [(year, month) for year, month, _ in overview] == [
        (2027, 1), (2027, 2),
    ]
    assert overview[0][2] == [in_future_log, on_future_day]
    assert overview[1][2] == [in_month_page]
