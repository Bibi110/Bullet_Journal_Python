from datetime import date

from entry import Entry
from enums import Signifier, TaskStatus
from exceptions import InvalidStateTransitionError


class Task(Entry):
    def __init__(
        self,
        name: str,
        description: str,
        log_date: date,
        signifier: Signifier = Signifier.NONE,
    ) -> None:
        super().__init__(name, description, log_date, signifier)
        self._status: TaskStatus = TaskStatus.TODO

    @property
    def status(self) -> TaskStatus:
        return self._status

    def complete(self) -> None:
        if self._status in (
            TaskStatus.DONE,
            TaskStatus.CANCELLED,
            TaskStatus.MIGRATED,
        ):
            raise InvalidStateTransitionError("Cannot complete this task.")
        self._status = TaskStatus.DONE

    def cancel(self) -> None:
        if self._status in (TaskStatus.DONE, TaskStatus.MIGRATED):
            raise InvalidStateTransitionError("Cannot cancel this task.")
        self._status = TaskStatus.CANCELLED

    def migrate(self) -> None:
        if self._status != TaskStatus.TODO:
            raise InvalidStateTransitionError("Cannot migrate this task.")
        self._status = TaskStatus.MIGRATED

    def schedule(self) -> None:
        if self._status != TaskStatus.TODO:
            raise InvalidStateTransitionError("Cannot schedule this task.")
        self._status = TaskStatus.SCHEDULED


    def format_entry(self) ->str :
        temp_status: TaskStatus = self.status
        symbol: str = ""
        if temp_status == TaskStatus.TODO:
            symbol = "•"
        elif temp_status == TaskStatus.DONE:
            symbol = "X"
        elif temp_status == TaskStatus.MIGRATED:
            symbol = ">"
        elif temp_status == TaskStatus.SCHEDULED:
            symbol = "<"
        elif temp_status == TaskStatus.CANCELLED:
            symbol = "-"

        return  symbol+self.name