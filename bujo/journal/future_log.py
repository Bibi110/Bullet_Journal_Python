"""Future Log : ce qui est prévu pour les mois à venir."""

from bujo.journal.log import Log
from bujo.models.entry import Entry


class FutureLog(Log):
    """Vue sur les mois à venir.

    On y note ce qui est planifié pour plus tard. Chaque entrée est datée
    du mois visé (le 1er du mois si le jour n'est pas encore connu). Quand
    le mois arrive, ses entrées sont versées dans le Monthly Log par
    :meth:`bujo.journal.journal.BulletJournal.pull_from_future_log`.
    """

    @property
    def title(self) -> str:
        """Titre du log."""
        return "Future Log"

    def accepts(self, entry: Entry) -> bool:
        """Accepte toute entrée, quelle que soit sa date.

        Args:
            entry: entrée à tester.

        Returns:
            Toujours ``True``.
        """
        return True

    def months(self) -> list[tuple[int, int]]:
        """Liste les mois pour lesquels quelque chose est planifié.

        Returns:
            Les couples ``(année, mois)``, sans doublon, du plus proche au
            plus lointain.
        """
        found = {
            (entry.log_date.year, entry.log_date.month)
            for entry in self._entries.values()
        }
        return sorted(found)

    def entries_for_month(self, year: int, month: int) -> list[Entry]:
        """Retourne les entrées planifiées pour un mois.

        Args:
            year: année visée.
            month: mois visé, de 1 à 12.

        Returns:
            Les entrées dont la date tombe dans ce mois, dans l'ordre
            d'ajout.
        """
        return [
            entry for entry in self._entries.values()
            if entry.log_date.year == year and entry.log_date.month == month
        ]
