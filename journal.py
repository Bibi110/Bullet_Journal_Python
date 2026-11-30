from datetime import date

from daily_log import DailyLog
from entry import Entry
from exceptions import BujoError, EntryNotFoundError, InvalidDateError
from task import Task


class BulletJournal:
    def __init__(self) -> None:
        self._daily_logs: dict[date, DailyLog] = {}

    def get_or_create_daily_log(self, log_date: date) -> DailyLog:
        if log_date not in self._daily_logs:
            self._daily_logs[log_date] = DailyLog(log_date)
        return self._daily_logs[log_date]

    def add_entry(self, entry: Entry) -> None:
        log: DailyLog = self.get_or_create_daily_log(entry.log_date)
        log.add_entry(entry)

    def get_daily_log(self, log_date: date) -> DailyLog:
        if log_date not in self._daily_logs:
            raise EntryNotFoundError(f"Daily log not found for {log_date}.")
        return self._daily_logs[log_date]

    def migrate_task(
        self, task_id: str, source_date: date, target_date: date
    ) -> Task:
        if target_date <= source_date:
            raise InvalidDateError("Target date must be after source date.")

        source_log: DailyLog = self.get_daily_log(source_date)
        entry: Entry = source_log.get_entry(task_id)

        if not isinstance(entry, Task):
            raise BujoError("Only tasks can be migrated.")

        entry.migrate()

        new_task = Task(
            name=entry.name,
            description=entry.description,
            log_date=target_date,
            signifier=entry.signifier,
        )
        self.add_entry(new_task)
        return new_task