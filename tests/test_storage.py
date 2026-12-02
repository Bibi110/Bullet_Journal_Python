"""Tests de la sauvegarde et du rechargement JSON."""

import json
from datetime import date, time

import pytest

from bujo import (
    Event,
    Note,
    Signifier,
    StorageError,
    Task,
    TaskStatus,
    load_journal,
    save_journal,
)
from bujo.storage.json_storage import (
    entry_from_dict,
    journal_from_dict,
    journal_to_dict,
)

from .conftest import DAY, NEXT_DAY

EMPTY = (
    '"monthly_logs": {}, "future_log": [], "collections": {}'
)


def test_round_trip_keeps_everything(filled_journal, tmp_path):
    """Un journal sauvegardé puis rechargé est identique."""
    journal = filled_journal
    task = journal.get_daily_log(DAY).get_tasks()[0]
    copy = journal.migrate_task(task.id, NEXT_DAY)
    journal.complete_task(copy.id)
    journal.add_monthly_entry(Task("Impôts", "", date(2026, 11, 1)))
    journal.add_future_entry(Event("Salon", "", date(2027, 3, 12)))
    journal.create_collection("Lecture")
    journal.add_to_collection("Lecture", Note("Dune", "Herbert", DAY))

    path = tmp_path / "sous-dossier" / "journal.json"
    save_journal(journal, path)
    loaded = load_journal(path)

    assert journal_to_dict(loaded) == journal_to_dict(journal)
    loaded_task = loaded.find_entry(task.id)
    assert loaded_task.status == TaskStatus.MIGRATED
    assert loaded_task.signifier == Signifier.PRIORITY
    assert loaded_task.creation_date == task.creation_date
    assert loaded.find_entry(copy.id).status == TaskStatus.DONE
    event = loaded.get_daily_log(DAY).get_events()[0]
    assert event.event_time == time(14, 30)


def test_save_leaves_no_temporary_file(journal, tmp_path):
    """Le fichier temporaire d'écriture ne reste pas sur le disque."""
    save_journal(journal, tmp_path / "journal.json")
    assert [item.name for item in tmp_path.iterdir()] == ["journal.json"]


def test_saved_file_is_readable_json(filled_journal, tmp_path):
    """Le fichier est du JSON lisible, accents compris."""
    path = tmp_path / "journal.json"
    save_journal(filled_journal, path)
    text = path.read_text(encoding="utf-8")
    assert "Réunion projet" in text
    assert json.loads(text)["version"] == 1


def test_save_in_unwritable_place(journal, tmp_path):
    """Une écriture impossible lève une erreur de stockage."""
    blocker = tmp_path / "fichier"
    blocker.write_text("x", encoding="utf-8")
    with pytest.raises(StorageError):
        save_journal(journal, blocker / "journal.json")


def test_load_missing_file(tmp_path):
    """Charger un fichier absent lève une erreur de stockage."""
    with pytest.raises(StorageError):
        load_journal(tmp_path / "absent.json")


@pytest.mark.parametrize(
    "content",
    [
        "ceci n'est pas du JSON",
        "[]",
        "{}",
        '{"version": 99, "daily_logs": {}, ' + EMPTY + "}",
        '{"version": 1, "daily_logs": {"pas-une-date": []}, ' + EMPTY + "}",
        '{"version": 1, "daily_logs": {}, "monthly_logs": {"2026-13": []},'
        ' "future_log": [], "collections": {}}',
        '{"version": 1, "daily_logs": {}, "monthly_logs": {},'
        ' "future_log": [{"type": "task"}], "collections": {}}',
    ],
)
def test_load_invalid_file(tmp_path, content):
    """Un fichier mal formé lève une erreur de stockage."""
    path = tmp_path / "journal.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(StorageError):
        load_journal(path)


def test_entry_in_wrong_daily_log_is_rejected():
    """Une entrée rangée sous une mauvaise date est refusée."""
    data = {
        "version": 1,
        "daily_logs": {"2026-11-25": [Task("A", "", DAY).to_dict()]},
        "monthly_logs": {},
        "future_log": [],
        "collections": {},
    }
    with pytest.raises(StorageError):
        journal_from_dict(data)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("type", "inconnu"),
        ("name", ""),
        ("log_date", "pas-une-date"),
        ("signifier", "INCONNU"),
        ("status", "INCONNU"),
        ("creation_date", None),
    ],
)
def test_entry_from_dict_invalid_field(field, value):
    """Un champ invalide lève une erreur de stockage."""
    data = Task("Courses", "", DAY).to_dict()
    data[field] = value
    with pytest.raises(StorageError):
        entry_from_dict(data)


def test_entry_from_dict_invalid_event_time():
    """Une heure invalide lève une erreur de stockage."""
    data = Event("Réunion", "", DAY, time(9, 0)).to_dict()
    data["event_time"] = "25:99"
    with pytest.raises(StorageError):
        entry_from_dict(data)


def test_destination_survives_save_and_old_files_still_load(tmp_path):
    """La destination est sauvegardée ; un fichier sans elle se charge."""
    from bujo import BulletJournal

    journal = BulletJournal()
    task = journal.add_task("Réviser", "", DAY)
    journal.migrate_task(task.id, NEXT_DAY)
    path = tmp_path / "journal.json"
    save_journal(journal, path)
    assert load_journal(path).find_entry(task.id).destination == "2026-11-25"

    data = json.loads(path.read_text(encoding="utf-8"))
    for entry in data["daily_logs"]["2026-11-24"]:
        del entry["destination"]
    path.write_text(json.dumps(data), encoding="utf-8")
    assert load_journal(path).find_entry(task.id).destination is None
