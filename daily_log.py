from datetime import date

from entry import Entry
from enums import TaskStatus
from exceptions import EntryNotFoundError, InvalidDateError
from task import Task


class DailyLog:
    def __init__(self, log_date: date) -> None:
        self.log_date: date = log_date
        self._entries: dict[str, Entry] = {}

    def add_entry(self, entry: Entry) -> None:
        if entry.log_date == self.log_date:
            self._entries[entry.id] = entry
        else:
            raise InvalidDateError("Entry date does not match log date.")

    def get_entry(self, entry_id: str) -> Entry:
        if entry_id not in self._entries:
            raise EntryNotFoundError(f"Entry {entry_id} not found.")
        return self._entries[entry_id]

    def remove_entry(self, entry_id: str) -> None:
        if entry_id not in self._entries:
            raise EntryNotFoundError(f"Entry {entry_id} not found.")
        del self._entries[entry_id]

    def get_todo_tasks(self) -> list[Task]:
        tasks: list[Task] = []
        for temp_entry in self._entries.values():
            if isinstance(temp_entry, Task) and temp_entry.status == TaskStatus.TODO:
                tasks.append(temp_entry)
        return tasks