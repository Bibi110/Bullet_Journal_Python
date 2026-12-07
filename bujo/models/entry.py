"""Classe de base des entrées du journal."""

import uuid
from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import Any

from bujo.exceptions import EmptyNameError, InvalidDateError
from bujo.models.enums import Signifier


class Entry(ABC):
    """Entrée abstraite du journal.

    Une entrée est une ligne du journal : une tâche, un événement ou une
    note. Cette classe porte ce qui est commun aux trois ; chaque classe
    dérivée définit son symbole et son affichage.

    Deux entrées peuvent porter le même nom : c'est l'identifiant ``id``
    qui les distingue.

    Attributes:
        KIND: nom du type d'entrée, utilisé pour la sauvegarde JSON.
    """

    KIND: str = "entry"

    def __init__(
        self,
        name: str,
        description: str = "",
        log_date: date | None = None,
        signifier: Signifier = Signifier.NONE,
        entry_id: str | None = None,
        creation_date: datetime | None = None,
    ) -> None:
        """Crée une entrée.

        Args:
            name: nom de l'entrée, non vide.
            description: texte libre, facultatif.
            log_date: jour du log auquel l'entrée appartient. Par défaut,
                la date du jour.
            signifier: signifiant (priorité, idée) ou ``Signifier.NONE``.
            entry_id: identifiant à réutiliser. À ne renseigner que lors
                du rechargement d'un journal sauvegardé ; sinon un
                identifiant unique est généré.
            creation_date: date de création à réutiliser lors d'un
                rechargement. Par défaut, l'instant présent.

        Raises:
            EmptyNameError: si ``name`` est vide ou ne contient que des
                espaces.
            InvalidDateError: si ``log_date`` n'est pas une date.
        """
        if log_date is None:
            log_date = date.today()
        # datetime hérite de date : on le refuse explicitement, sinon une
        # entrée datée « à la seconde » ne retrouverait jamais son log.
        if not isinstance(log_date, date) or isinstance(log_date, datetime):
            raise InvalidDateError(
                "La date du log doit être un objet date."
            )

        self._id: str = entry_id or str(uuid.uuid4())
        self.name = name
        self.description: str = description
        self._creation_date: datetime = creation_date or datetime.now()
        self._log_date: date = log_date
        self.signifier: Signifier = signifier

    @property
    def id(self) -> str:
        """Identifiant unique de l'entrée (lecture seule)."""
        return self._id

    @property
    def name(self) -> str:
        """Nom de l'entrée.

        Raises:
            EmptyNameError: à l'écriture, si le nouveau nom est vide.
        """
        return self._name

    @name.setter
    def name(self, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise EmptyNameError("Le nom ne peut pas être vide.")
        self._name: str = value.strip()

    @property
    def creation_date(self) -> datetime:
        """Date et heure de création de l'entrée (lecture seule)."""
        return self._creation_date

    @property
    def log_date(self) -> date:
        """Jour du log auquel l'entrée appartient (lecture seule).

        Une entrée ne change pas de date : la migration crée une copie
        dans le log d'arrivée.
        """
        return self._log_date

    @property
    @abstractmethod
    def symbol(self) -> str:
        """Symbole du rapid logging affiché devant l'entrée."""

    @abstractmethod
    def format_entry(self) -> str:
        """Retourne l'entrée sous forme de texte, sans le signifiant.

        Returns:
            Le symbole suivi du nom, par exemple ``"• Faire les courses"``.
        """

    def to_dict(self) -> dict[str, Any]:
        """Convertit l'entrée en dictionnaire prêt pour le JSON.

        Les classes dérivées complètent ce dictionnaire avec leurs propres
        attributs.

        Returns:
            Un dictionnaire ne contenant que des types simples (chaînes).
        """
        return {
            "type": self.KIND,
            "id": self._id,
            "name": self._name,
            "description": self.description,
            "creation_date": self._creation_date.isoformat(),
            "log_date": self._log_date.isoformat(),
            "signifier": self.signifier.name,
        }

    def __str__(self) -> str:
        """Retourne la ligne complète : signifiant puis entrée."""
        if self.signifier.value:
            return f"{self.signifier.value} {self.format_entry()}"
        return self.format_entry()

    def __repr__(self) -> str:
        """Retourne une représentation utile au débogage."""
        return (
            f"{type(self).__name__}(id={self._id!r}, name={self._name!r}, "
            f"log_date={self._log_date.isoformat()})"
        )
