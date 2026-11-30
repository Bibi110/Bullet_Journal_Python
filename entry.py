import uuid
from datetime import date, datetime

from enums import Signifier
from exceptions import EmptyNameError
from abc import ABC, abstractmethod


class Entry(ABC):
    def __init__(
        self,
        name: str,
        description: str,
        log_date: date,
        signifier: Signifier = Signifier.NONE,
    ) -> None:
        if not name.strip():
            raise EmptyNameError("Name cannot be empty.")

        self._id: str = str(uuid.uuid4())
        self.name: str = name
        self.description: str = description
        self._creation_date: datetime = datetime.now()
        self.log_date: date = log_date
        self.signifier: Signifier = signifier

    @property
    def id(self) -> str:
        return self._id

    @property
    def creation_date(self) -> datetime:
        return self._creation_date

    @abstractmethod
    def format_entry(self)->str:
        pass

    def __str__(self) -> str:
        if self.signifier.value:
            prefix = self.signifier.value+" "
        else:
            prefix = ""
        return prefix+self.format_entry()




