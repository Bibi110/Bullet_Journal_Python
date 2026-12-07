"""Événement du journal."""

from datetime import date, datetime, time
from typing import Any

from bujo.exceptions import InvalidDateError
from bujo.models.entry import Entry
from bujo.models.enums import EVENT_SYMBOL, Signifier


class Event(Entry):
    """Événement : quelque chose qui a lieu un jour donné.

    Attributes:
        event_time: heure de l'événement, ou ``None`` s'il dure la journée
            ou si l'heure est inconnue.
    """

    KIND: str = "event"

    def __init__(
        self,
        name: str,
        description: str = "",
        log_date: date | None = None,
        event_time: time | None = None,
        signifier: Signifier = Signifier.NONE,
        entry_id: str | None = None,
        creation_date: datetime | None = None,
    ) -> None:
        """Crée un événement.

        Args:
            name: nom de l'événement, non vide.
            description: texte libre, facultatif.
            log_date: jour de l'événement. Par défaut, la date du jour.
            event_time: heure de l'événement, facultative.
            signifier: signifiant (priorité, idée) ou ``Signifier.NONE``.
            entry_id: identifiant à réutiliser lors d'un rechargement.
            creation_date: date de création à réutiliser lors d'un
                rechargement.

        Raises:
            EmptyNameError: si ``name`` est vide.
            InvalidDateError: si ``log_date`` n'est pas une date ou si
                ``event_time`` n'est pas une heure.
        """
        super().__init__(
            name, description, log_date, signifier, entry_id, creation_date
        )
        if event_time is not None and not isinstance(event_time, time):
            raise InvalidDateError(
                "L'heure de l'événement doit être un objet time."
            )
        self.event_time: time | None = event_time

    @property
    def symbol(self) -> str:
        """Symbole du rapid logging d'un événement."""
        return EVENT_SYMBOL

    def format_entry(self) -> str:
        """Retourne l'événement sous forme de texte, sans le signifiant.

        Returns:
            Le symbole, l'heure si elle est connue, puis le nom. Exemple :
            ``"○ 14:30 Réunion projet"``.
        """
        if self.event_time is not None:
            return f"{self.symbol} {self.event_time:%H:%M} {self.name}"
        return f"{self.symbol} {self.name}"

    def to_dict(self) -> dict[str, Any]:
        """Convertit l'événement en dictionnaire prêt pour le JSON.

        Returns:
            Le dictionnaire de :meth:`Entry.to_dict`, complété par l'heure
            (``None`` si elle est absente).
        """
        data = super().to_dict()
        if self.event_time is None:
            data["event_time"] = None
        else:
            data["event_time"] = self.event_time.strftime("%H:%M")
        return data
