"""Monthly Log : la vue d'un mois."""

from datetime import date

from bujo.exceptions import InvalidDateError
from bujo.journal.log import Log
from bujo.models.entry import Entry

# Noms écrits en dur plutôt qu'obtenus par le module locale : le résultat
# est le même sur toutes les machines, quel que soit leur réglage.
MONTH_NAMES: tuple[str, ...] = (
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet",
    "Août", "Septembre", "Octobre", "Novembre", "Décembre",
)


def check_month(year: int, month: int) -> None:
    """Vérifie qu'un couple année/mois désigne un mois réel.

    Args:
        year: année, de 1 à 9999.
        month: mois, de 1 à 12.

    Raises:
        InvalidDateError: si l'année ou le mois est hors limites.
    """
    try:
        date(year, month, 1)
    except (TypeError, ValueError) as error:
        raise InvalidDateError(
            f"Mois invalide : {year}-{month}."
        ) from error


def next_month(year: int, month: int) -> tuple[int, int]:
    """Calcule le mois qui suit un mois donné.

    Args:
        year: année du mois de départ.
        month: mois de départ, de 1 à 12.

    Returns:
        Le couple ``(année, mois)`` du mois suivant. Décembre renvoie
        janvier de l'année suivante.
    """
    if month == 12:
        return year + 1, 1
    return year, month + 1


class MonthlyLog(Log):
    """Vue d'un mois : les tâches et événements à l'échelle du mois.

    Il accepte les entrées dont la date tombe dans ce mois. Par
    convention, une entrée « du mois » sans jour précis est datée du 1er.
    """

    def __init__(self, year: int, month: int) -> None:
        """Crée le Monthly Log d'un mois.

        Args:
            year: année.
            month: mois, de 1 à 12.

        Raises:
            InvalidDateError: si le mois n'existe pas.
        """
        super().__init__()
        check_month(year, month)
        self._year: int = year
        self._month: int = month

    @property
    def year(self) -> int:
        """Année du log (lecture seule)."""
        return self._year

    @property
    def month(self) -> int:
        """Mois du log, de 1 à 12 (lecture seule)."""
        return self._month

    @property
    def title(self) -> str:
        """Titre du log, par exemple ``"Novembre 2026"``."""
        return f"{MONTH_NAMES[self._month - 1]} {self._year}"

    def accepts(self, entry: Entry) -> bool:
        """Indique si l'entrée est datée du mois du log.

        Args:
            entry: entrée à tester.

        Returns:
            ``True`` si l'année et le mois de l'entrée sont ceux du log.
        """
        return (
            entry.log_date.year == self._year
            and entry.log_date.month == self._month
        )
