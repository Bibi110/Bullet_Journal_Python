"""Tâche du journal et règles de son cycle de vie."""

import logging
from datetime import date, datetime
from typing import Any

from bujo.exceptions import InvalidStateTransitionError
from bujo.models.entry import Entry
from bujo.models.enums import TASK_SYMBOLS, Signifier, TaskStatus

logger = logging.getLogger(__name__)

# Transitions autorisées : pour chaque état, les états atteignables.
# Regrouper les règles dans une seule table évite de les disperser dans
# chaque méthode. MIGRATED et SCHEDULED sont définitifs, car une copie de
# la tâche existe déjà dans un autre log.
ALLOWED_TRANSITIONS: dict[TaskStatus, tuple[TaskStatus, ...]] = {
    TaskStatus.TODO: (
        TaskStatus.DONE,
        TaskStatus.MIGRATED,
        TaskStatus.SCHEDULED,
        TaskStatus.CANCELLED,
    ),
    TaskStatus.DONE: (TaskStatus.TODO,),
    TaskStatus.CANCELLED: (TaskStatus.TODO,),
    TaskStatus.MIGRATED: (),
    TaskStatus.SCHEDULED: (),
}


class Task(Entry):
    """Tâche : une action à réaliser.

    Cycle de vie::

        TODO --complete()--> DONE ------reopen()--> TODO
        TODO --cancel()----> CANCELLED --reopen()--> TODO
        TODO --migrate()---> MIGRATED   (définitif)
        TODO --schedule()--> SCHEDULED  (définitif)

    Toute autre transition lève :class:`InvalidStateTransitionError`.
    """

    KIND: str = "task"

    def __init__(
        self,
        name: str,
        description: str = "",
        log_date: date | None = None,
        signifier: Signifier = Signifier.NONE,
        status: TaskStatus = TaskStatus.TODO,
        entry_id: str | None = None,
        creation_date: datetime | None = None,
        destination: str | None = None,
    ) -> None:
        """Crée une tâche.

        Args:
            name: nom de la tâche, non vide.
            description: texte libre, facultatif.
            log_date: jour du log auquel la tâche appartient. Par défaut,
                la date du jour.
            signifier: signifiant (priorité, idée) ou ``Signifier.NONE``.
            status: état initial. À ne renseigner que lors du rechargement
                d'un journal sauvegardé.
            entry_id: identifiant à réutiliser lors d'un rechargement.
            creation_date: date de création à réutiliser lors d'un
                rechargement.
            destination: destination à réutiliser lors d'un rechargement
                (voir :attr:`destination`).

        Raises:
            EmptyNameError: si ``name`` est vide.
            InvalidDateError: si ``log_date`` n'est pas une date.
        """
        super().__init__(
            name, description, log_date, signifier, entry_id, creation_date
        )
        self._status: TaskStatus = status
        self._destination: str | None = destination

    @property
    def status(self) -> TaskStatus:
        """État actuel de la tâche (lecture seule).

        L'état ne se modifie que par les méthodes de transition, qui
        vérifient les règles du cycle de vie.
        """
        return self._status

    @property
    def destination(self) -> str | None:
        """Où la tâche a été reportée (lecture seule).

        Sur papier, on sait où l'on a recopié une tâche marquée ``>`` ou
        ``<`` ; ici, cette information est gardée avec la tâche d'origine.

        Returns:
            ``"AAAA-MM-JJ"`` pour un report à un jour, ``"AAAA-MM"`` pour
            un report à un mois ou une planification dans le Future Log,
            ``None`` si la tâche n'a pas été reportée.
        """
        return self._destination

    @property
    def symbol(self) -> str:
        """Symbole du rapid logging correspondant à l'état de la tâche."""
        return TASK_SYMBOLS[self._status]

    def _change_status(self, new_status: TaskStatus) -> None:
        """Applique une transition après avoir vérifié qu'elle est permise.

        Args:
            new_status: état à atteindre.

        Raises:
            InvalidStateTransitionError: si la transition n'est pas dans
                ``ALLOWED_TRANSITIONS``.
        """
        if new_status not in ALLOWED_TRANSITIONS[self._status]:
            logger.error(
                "Transition interdite %s -> %s pour la tâche %s",
                self._status.value, new_status.value, self.id,
            )
            raise InvalidStateTransitionError(
                f"Transition interdite : {self._status.value} -> "
                f"{new_status.value}."
            )
        logger.debug(
            "Tâche %s : %s -> %s",
            self.id, self._status.value, new_status.value,
        )
        self._status = new_status

    def complete(self) -> None:
        """Marque la tâche comme terminée.

        Raises:
            InvalidStateTransitionError: si la tâche n'est pas à faire.
        """
        self._change_status(TaskStatus.DONE)

    def cancel(self) -> None:
        """Abandonne la tâche.

        Raises:
            InvalidStateTransitionError: si la tâche n'est pas à faire.
        """
        self._change_status(TaskStatus.CANCELLED)

    def migrate(self, destination: str | None = None) -> None:
        """Marque la tâche comme migrée vers un autre jour ou mois.

        Cette méthode ne change que l'état. La copie dans le log d'arrivée
        est créée par :meth:`bujo.journal.journal.BulletJournal.migrate_task`.

        Args:
            destination: jour (``"AAAA-MM-JJ"``) ou mois (``"AAAA-MM"``)
                d'arrivée, gardé dans :attr:`destination`.

        Raises:
            InvalidStateTransitionError: si la tâche n'est pas à faire.
        """
        self._change_status(TaskStatus.MIGRATED)
        self._destination = destination

    def schedule(self, destination: str | None = None) -> None:
        """Marque la tâche comme planifiée dans le Future Log.

        Args:
            destination: mois visé (``"AAAA-MM"``), gardé dans
                :attr:`destination`.

        Raises:
            InvalidStateTransitionError: si la tâche n'est pas à faire.
        """
        self._change_status(TaskStatus.SCHEDULED)
        self._destination = destination

    def reopen(self) -> None:
        """Remet à faire une tâche terminée ou abandonnée.

        Raises:
            InvalidStateTransitionError: si la tâche est déjà à faire,
                migrée ou planifiée.
        """
        self._change_status(TaskStatus.TODO)

    def duplicate(self, log_date: date) -> "Task":
        """Crée une copie à faire de la tâche pour une autre date.

        La copie reprend le nom, la description et le signifiant, mais
        reçoit un nouvel identifiant.

        Args:
            log_date: date du log d'arrivée.

        Returns:
            La nouvelle tâche, à l'état ``TODO``.
        """
        return Task(self.name, self.description, log_date, self.signifier)

    def format_entry(self) -> str:
        """Retourne la tâche sous forme de texte, sans le signifiant.

        Returns:
            Le symbole de l'état suivi du nom. Le nom d'une tâche
            abandonnée est barré (``~~nom~~``).
        """
        if self._status == TaskStatus.CANCELLED:
            return f"{self.symbol} ~~{self.name}~~"
        return f"{self.symbol} {self.name}"

    def to_dict(self) -> dict[str, Any]:
        """Convertit la tâche en dictionnaire prêt pour le JSON.

        Returns:
            Le dictionnaire de :meth:`Entry.to_dict`, complété par l'état
            et la destination.
        """
        data = super().to_dict()
        data["status"] = self._status.name
        data["destination"] = self._destination
        return data
