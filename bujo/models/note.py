"""Note du journal."""

from bujo.models.entry import Entry
from bujo.models.enums import NOTE_SYMBOL


class Note(Entry):
    """Note : une information à retenir, sans action à réaliser.

    Une note n'a pas d'état : elle ne peut être ni terminée ni migrée.
    """

    KIND: str = "note"

    @property
    def symbol(self) -> str:
        """Symbole du rapid logging d'une note."""
        return NOTE_SYMBOL

    def format_entry(self) -> str:
        """Retourne la note sous forme de texte, sans le signifiant.

        Returns:
            Le symbole suivi du nom. Exemple : ``"– Idée d'architecture"``.
        """
        return f"{self.symbol} {self.name}"
