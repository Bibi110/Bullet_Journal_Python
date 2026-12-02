"""Collection : une page thématique libre."""

from bujo.exceptions import EmptyNameError
from bujo.journal.log import Log
from bujo.models.entry import Entry


class Collection(Log):
    """Page thématique : liste de lecture, projet, courses, etc.

    Une collection regroupe des entrées par sujet et non par date : elle
    accepte donc toutes les entrées.
    """

    def __init__(self, name: str) -> None:
        """Crée une collection vide.

        Args:
            name: nom de la collection, non vide.

        Raises:
            EmptyNameError: si ``name`` est vide.
        """
        super().__init__()
        if not isinstance(name, str) or not name.strip():
            raise EmptyNameError(
                "Le nom de la collection ne peut pas être vide."
            )
        self._name: str = name.strip()

    @property
    def name(self) -> str:
        """Nom de la collection (lecture seule)."""
        return self._name

    @property
    def title(self) -> str:
        """Titre du log : le nom de la collection."""
        return self._name

    def accepts(self, entry: Entry) -> bool:
        """Accepte toute entrée, quelle que soit sa date.

        Args:
            entry: entrée à tester.

        Returns:
            Toujours ``True``.
        """
        return True
