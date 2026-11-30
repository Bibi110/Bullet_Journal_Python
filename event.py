from datetime import date, time

from entry import Entry
from enums import Signifier


class Event(Entry):
    def __init__(
        self,
        name: str,
        description: str,
        log_date: date,
        event_time: time | None = None,
        signifier: Signifier = Signifier.NONE,
    ) -> None:
        super().__init__(name, description, log_date, signifier)
        self.event_time: time | None = event_time

        def format_entry(self) -> str:
            if(self.event_time is not None):
                temp_time = self.event_time.strftime("%H:%M")
                return "O"+" "+temp_time+" "+self.name
            else:
                return "O"+" "+self.name
