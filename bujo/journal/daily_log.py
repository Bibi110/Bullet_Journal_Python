"""Daily Log : le journal d'une journée."""

from datetime import date, datetime

from bujo.exceptions import InvalidDateError
from bujo.journal.log import Log
from bujo.models.entry import Entry


class DailyLog(Log):
    """Journal d'une journée, rempli au fil de l'eau.

    Il n'accepte que les entrées datées de ce jour.
    """

    def __init__(self, log_date: date) -> None:
        """Crée le Daily Log d'un jour.

        Args:
            log_date: jour couvert par le log.

        Raises:
            InvalidDateError: si ``log_date`` n'est pas une date.
        """
        super().__init__()
        if not isinstance(log_date, date) or isinstance(log_date, datetime):
            raise InvalidDateError(
                "La date du log doit être un objet date."
            )
        self._log_date: date = log_date

    @property
    def log_date(self) -> date:
        """Jour couvert par le log (lecture seule)."""
        return self._log_date

    @property
    def title(self) -> str:
        """Titre du log, par exemple ``"Journal du 24/11/2026"``."""
        return f"Journal du {self._log_date:%d/%m/%Y}"

    def accepts(self, entry: Entry) -> bool:
        """Indique si l'entrée est datée du jour du log.

        Args:
            entry: entrée à tester.

        Returns:
            ``True`` si ``entry.log_date`` est le jour du log.
        """
        return entry.log_date == self._log_date
