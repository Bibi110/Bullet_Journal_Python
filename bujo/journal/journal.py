"""Le journal : point d'entrée principal de la bibliothèque."""

import logging
from datetime import date, time

from bujo.exceptions import (
    BujoError,
    EntryNotFoundError,
    InvalidDateError,
    InvalidStateTransitionError,
    LogNotFoundError,
)
from bujo.journal.collection import Collection
from bujo.journal.daily_log import DailyLog
from bujo.journal.future_log import FutureLog
from bujo.journal.index import IndexLine
from bujo.journal.log import Log
from bujo.journal.monthly_log import MonthlyLog, check_month, next_month
from bujo.models.entry import Entry
from bujo.models.enums import Signifier, TaskStatus
from bujo.models.event import Event
from bujo.models.note import Note
from bujo.models.task import Task

logger = logging.getLogger(__name__)

# Valeur par défaut qui distingue « ne pas changer l'heure » de « retirer
# l'heure » (None) dans BulletJournal.edit_entry.
KEEP = object()


class BulletJournal:
    """Journal complet : Daily Logs, Monthly Logs, Future Log, collections.

    Le journal range chaque entrée dans le bon log et applique les gestes
    de la méthode : terminer, abandonner, migrer, planifier.

    Structures de données retenues :

    * les Daily Logs dans un dictionnaire indexé par ``date`` ;
    * les Monthly Logs dans un dictionnaire indexé par ``(année, mois)`` ;
    * les collections dans un dictionnaire indexé par nom.

    Retrouver un log à partir de sa date ou de son nom est ainsi immédiat.

    Example:
        >>> journal = BulletJournal()
        >>> task = journal.add_task("Faire les courses")
        >>> journal.complete_task(task.id)
        >>> journal.get_todo_tasks()
        []
    """

    def __init__(self) -> None:
        """Crée un journal vide."""
        self._daily_logs: dict[date, DailyLog] = {}
        self._monthly_logs: dict[tuple[int, int], MonthlyLog] = {}
        self._future_log: FutureLog = FutureLog()
        self._collections: dict[str, Collection] = {}

    # ------------------------------------------------------------------
    # Accès aux logs
    # ------------------------------------------------------------------

    @property
    def daily_logs(self) -> list[DailyLog]:
        """Daily Logs du journal, du plus ancien au plus récent."""
        return [self._daily_logs[day] for day in sorted(self._daily_logs)]

    @property
    def monthly_logs(self) -> list[MonthlyLog]:
        """Monthly Logs du journal, du plus ancien au plus récent."""
        return [self._monthly_logs[key] for key in sorted(self._monthly_logs)]

    @property
    def future_log(self) -> FutureLog:
        """Future Log du journal."""
        return self._future_log

    @property
    def collections(self) -> list[Collection]:
        """Collections du journal, triées par nom."""
        return [self._collections[name] for name in sorted(self._collections)]

    def get_or_create_daily_log(self, log_date: date) -> DailyLog:
        """Retourne le Daily Log d'un jour, en le créant s'il n'existe pas.

        Args:
            log_date: jour demandé.

        Returns:
            Le Daily Log de ce jour.

        Raises:
            InvalidDateError: si ``log_date`` n'est pas une date.
        """
        if log_date not in self._daily_logs:
            self._daily_logs[log_date] = DailyLog(log_date)
            logger.debug("Daily Log créé pour le %s", log_date)
        return self._daily_logs[log_date]

    def get_daily_log(self, log_date: date) -> DailyLog:
        """Retourne le Daily Log d'un jour.

        Args:
            log_date: jour demandé.

        Returns:
            Le Daily Log de ce jour.

        Raises:
            LogNotFoundError: si aucun Daily Log n'existe pour ce jour.
        """
        if log_date not in self._daily_logs:
            logger.error("Daily Log introuvable pour le %s", log_date)
            raise LogNotFoundError(
                f"Aucun Daily Log pour le {log_date}."
            )
        return self._daily_logs[log_date]

    def get_or_create_monthly_log(self, year: int, month: int) -> MonthlyLog:
        """Retourne le Monthly Log d'un mois, en le créant si besoin.

        Args:
            year: année.
            month: mois, de 1 à 12.

        Returns:
            Le Monthly Log de ce mois.

        Raises:
            InvalidDateError: si le mois n'existe pas.
        """
        key = (year, month)
        if key not in self._monthly_logs:
            self._monthly_logs[key] = MonthlyLog(year, month)
            logger.debug("Monthly Log créé pour %d-%02d", year, month)
        return self._monthly_logs[key]

    def get_monthly_log(self, year: int, month: int) -> MonthlyLog:
        """Retourne le Monthly Log d'un mois.

        Args:
            year: année.
            month: mois, de 1 à 12.

        Returns:
            Le Monthly Log de ce mois.

        Raises:
            LogNotFoundError: si aucun Monthly Log n'existe pour ce mois.
        """
        key = (year, month)
        if key not in self._monthly_logs:
            logger.error("Monthly Log introuvable pour %s-%s", year, month)
            raise LogNotFoundError(
                f"Aucun Monthly Log pour {year}-{month}."
            )
        return self._monthly_logs[key]

    def get_daily_logs_of_month(self, year: int, month: int) -> list[DailyLog]:
        """Retourne les Daily Logs existants d'un mois.

        Args:
            year: année.
            month: mois, de 1 à 12.

        Returns:
            Les Daily Logs de ce mois, du plus ancien au plus récent.
        """
        return [
            log for log in self.daily_logs
            if log.log_date.year == year and log.log_date.month == month
        ]

    def all_logs(self) -> list[Log]:
        """Retourne toutes les pages du journal.

        Returns:
            Les Daily Logs, les Monthly Logs, le Future Log puis les
            collections.
        """
        logs: list[Log] = []
        logs.extend(self.daily_logs)
        logs.extend(self.monthly_logs)
        logs.append(self._future_log)
        logs.extend(self.collections)
        return logs

    # ------------------------------------------------------------------
    # Collections
    # ------------------------------------------------------------------

    def create_collection(self, name: str) -> Collection:
        """Crée une collection, ou retourne celle qui porte déjà ce nom.

        Args:
            name: nom de la collection, non vide.

        Returns:
            La collection portant ce nom.

        Raises:
            EmptyNameError: si ``name`` est vide.
        """
        collection = Collection(name)
        if collection.name not in self._collections:
            self._collections[collection.name] = collection
            logger.info("Collection créée : %s", collection.name)
        return self._collections[collection.name]

    def get_or_create_collection(self, name: str) -> Collection:
        """Retourne une collection, en la créant sans bruit si besoin.

        Variante de :meth:`create_collection` pour le rechargement d'un
        journal : recréer en mémoire une collection qui existait déjà
        n'est pas une action de l'utilisateur, donc le message ne va
        qu'au niveau DEBUG.

        Args:
            name: nom de la collection, non vide.

        Returns:
            La collection portant ce nom.

        Raises:
            EmptyNameError: si ``name`` est vide.
        """
        collection = Collection(name)
        if collection.name not in self._collections:
            self._collections[collection.name] = collection
            logger.debug("Collection rechargée : %s", collection.name)
        return self._collections[collection.name]

    def get_collection(self, name: str) -> Collection:
        """Retourne une collection.

        Args:
            name: nom de la collection.

        Returns:
            La collection portant ce nom.

        Raises:
            LogNotFoundError: si aucune collection ne porte ce nom.
        """
        if name not in self._collections:
            logger.error("Collection introuvable : %s", name)
            raise LogNotFoundError(f"Collection « {name} » introuvable.")
        return self._collections[name]

    def remove_collection(self, name: str) -> None:
        """Supprime une collection et toutes ses entrées.

        Args:
            name: nom de la collection.

        Raises:
            LogNotFoundError: si aucune collection ne porte ce nom.
        """
        self.get_collection(name)
        del self._collections[name]
        logger.info("Collection supprimée : %s", name)

    def add_to_collection(self, name: str, entry: Entry) -> None:
        """Ajoute une entrée à une collection existante.

        Args:
            name: nom de la collection.
            entry: entrée à ajouter.

        Raises:
            LogNotFoundError: si aucune collection ne porte ce nom.
        """
        self.get_collection(name).add_entry(entry)
        logger.info("Entrée %s ajoutée à la collection %s", entry.id, name)

    # ------------------------------------------------------------------
    # Ajout d'entrées
    # ------------------------------------------------------------------

    def add_entry(self, entry: Entry) -> None:
        """Ajoute une entrée au Daily Log correspondant à sa date.

        Le Daily Log est créé s'il n'existe pas encore.

        Args:
            entry: entrée à ajouter.
        """
        self.get_or_create_daily_log(entry.log_date).add_entry(entry)
        logger.info(
            "Entrée ajoutée au %s : %s (%s)",
            entry.log_date, entry.name, entry.id,
        )

    def add_task(
        self,
        name: str,
        description: str = "",
        log_date: date | None = None,
        signifier: Signifier = Signifier.NONE,
    ) -> Task:
        """Crée une tâche et l'ajoute au Daily Log.

        Args:
            name: nom de la tâche, non vide.
            description: texte libre, facultatif.
            log_date: jour du log. Par défaut, le journal du jour.
            signifier: signifiant éventuel.

        Returns:
            La tâche créée, à l'état ``TODO``.

        Raises:
            EmptyNameError: si ``name`` est vide.
            InvalidDateError: si ``log_date`` n'est pas une date.
        """
        task = Task(name, description, log_date, signifier)
        self.add_entry(task)
        return task

    def add_event(
        self,
        name: str,
        description: str = "",
        log_date: date | None = None,
        event_time: time | None = None,
        signifier: Signifier = Signifier.NONE,
    ) -> Event:
        """Crée un événement et l'ajoute au Daily Log.

        Args:
            name: nom de l'événement, non vide.
            description: texte libre, facultatif.
            log_date: jour de l'événement. Par défaut, la date du jour.
            event_time: heure de l'événement, facultative.
            signifier: signifiant éventuel.

        Returns:
            L'événement créé.

        Raises:
            EmptyNameError: si ``name`` est vide.
            InvalidDateError: si la date ou l'heure est invalide.
        """
        event = Event(name, description, log_date, event_time, signifier)
        self.add_entry(event)
        return event

    def add_note(
        self,
        name: str,
        description: str = "",
        log_date: date | None = None,
        signifier: Signifier = Signifier.NONE,
    ) -> Note:
        """Crée une note et l'ajoute au Daily Log.

        Args:
            name: nom de la note, non vide.
            description: texte libre, facultatif.
            log_date: jour du log. Par défaut, le journal du jour.
            signifier: signifiant éventuel.

        Returns:
            La note créée.

        Raises:
            EmptyNameError: si ``name`` est vide.
            InvalidDateError: si ``log_date`` n'est pas une date.
        """
        note = Note(name, description, log_date, signifier)
        self.add_entry(note)
        return note

    def add_monthly_entry(self, entry: Entry) -> None:
        """Ajoute une entrée au Monthly Log du mois de sa date.

        Le Monthly Log est créé s'il n'existe pas encore.

        Args:
            entry: entrée à ajouter.
        """
        year, month = entry.log_date.year, entry.log_date.month
        self.get_or_create_monthly_log(year, month).add_entry(entry)
        logger.info(
            "Entrée ajoutée au mois %d-%02d : %s (%s)",
            year, month, entry.name, entry.id,
        )

    def add_future_entry(self, entry: Entry) -> None:
        """Ajoute une entrée au Future Log.

        Args:
            entry: entrée à ajouter, datée du mois visé.
        """
        self._future_log.add_entry(entry)
        logger.info(
            "Entrée ajoutée au Future Log : %s (%s)", entry.name, entry.id
        )

    # ------------------------------------------------------------------
    # Recherche et suppression d'entrées
    # ------------------------------------------------------------------

    def find_log_of(self, entry_id: str) -> Log:
        """Retourne la page du journal qui contient une entrée.

        Args:
            entry_id: identifiant de l'entrée.

        Returns:
            Le log ou la collection qui contient l'entrée.

        Raises:
            EntryNotFoundError: si l'entrée n'est nulle part dans le
                journal.
        """
        for log in self.all_logs():
            if log.has_entry(entry_id):
                return log
        logger.error("Entrée introuvable : %s", entry_id)
        raise EntryNotFoundError(f"Entrée {entry_id} introuvable.")

    def find_entry(self, entry_id: str) -> Entry:
        """Retourne une entrée à partir de son identifiant.

        Args:
            entry_id: identifiant de l'entrée.

        Returns:
            L'entrée correspondante.

        Raises:
            EntryNotFoundError: si l'entrée n'est nulle part dans le
                journal.
        """
        return self.find_log_of(entry_id).get_entry(entry_id)

    def find_by_name(self, name: str) -> list[Entry]:
        """Retourne les entrées portant un nom donné.

        Plusieurs entrées peuvent porter le même nom : cette recherche est
        une facilité, l'identifiant reste le moyen sûr de désigner une
        entrée.

        Args:
            name: nom recherché. La casse est ignorée.

        Returns:
            Les entrées dont le nom correspond, éventuellement aucune.
        """
        wanted = name.strip().lower()
        return [
            entry
            for log in self.all_logs()
            for entry in log.entries
            if entry.name.lower() == wanted
        ]

    def remove_entry(self, entry_id: str) -> Entry:
        """Supprime une entrée du journal.

        Args:
            entry_id: identifiant de l'entrée.

        Returns:
            L'entrée supprimée.

        Raises:
            EntryNotFoundError: si l'entrée n'existe pas.
        """
        entry = self.find_log_of(entry_id).remove_entry(entry_id)
        logger.info("Entrée supprimée : %s (%s)", entry.name, entry.id)
        return entry

    def get_todo_tasks(self, log_date: date | None = None) -> list[Task]:
        """Retourne les tâches en cours.

        Args:
            log_date: si renseigné, seules les tâches du Daily Log de ce
                jour sont retournées. Sinon, celles de tout le journal.

        Returns:
            Les tâches à l'état ``TODO``.
        """
        if log_date is not None:
            if log_date not in self._daily_logs:
                return []
            return self._daily_logs[log_date].get_todo_tasks()
        tasks: list[Task] = []
        for log in self.all_logs():
            tasks.extend(log.get_todo_tasks())
        return tasks

    def change_type(self, entry_id: str, kind: str) -> Entry:
        """Change le type d'une entrée : tâche, événement ou note.

        L'entrée garde son identifiant, son nom, sa description, sa date,
        son signifiant, sa date de création et sa place dans le log. Une
        entrée qui devient une tâche est à faire ; un événement n'a pas
        d'heure.

        Args:
            entry_id: identifiant de l'entrée.
            kind: ``"task"``, ``"event"`` ou ``"note"``.

        Returns:
            L'entrée sous son nouveau type (l'entrée elle-même si le type
            ne change pas).

        Raises:
            EntryNotFoundError: si l'entrée n'existe pas.
            InvalidStateTransitionError: si l'entrée est une tâche qui
                n'est plus à faire : terminée, migrée, planifiée ou
                abandonnée, elle garde son type pour ne pas perdre son
                historique.
            BujoError: si le type demandé est inconnu.
        """
        classes = {"task": Task, "event": Event, "note": Note}
        if kind not in classes:
            raise BujoError(f"Type d'entrée inconnu : {kind!r}.")
        log = self.find_log_of(entry_id)
        entry = log.get_entry(entry_id)
        if entry.KIND == kind:
            return entry
        if isinstance(entry, Task) and entry.status is not TaskStatus.TODO:
            logger.error("Type figé pour la tâche %s (%s)",
                         entry_id, entry.status.value)
            raise InvalidStateTransitionError(
                "Une tâche terminée, migrée, planifiée ou abandonnée garde "
                "son type."
            )
        new_entry = classes[kind](
            entry.name,
            entry.description,
            entry.log_date,
            signifier=entry.signifier,
            entry_id=entry.id,
            creation_date=entry.creation_date,
        )
        log.replace_entry(new_entry)
        logger.info("Type changé : %s devient %s (%s)",
                    entry.KIND, kind, entry_id)
        return new_entry

    def edit_entry(
        self,
        entry_id: str,
        name: str | None = None,
        description: str | None = None,
        signifier: Signifier | None = None,
        event_time: time | None | object = KEEP,
    ) -> Entry:
        """Modifie une entrée sans changer son identifiant ni son état.

        Seuls les champs renseignés sont modifiés. La date, le type et
        l'état ne se modifient pas : pour changer de jour, on migre ; pour
        changer d'état, on utilise les méthodes du cycle de vie.

        Args:
            entry_id: identifiant de l'entrée.
            name: nouveau nom, non vide.
            description: nouvelle description (``""`` pour l'effacer).
            signifier: nouveau signifiant (``Signifier.NONE`` pour le
                retirer).
            event_time: nouvelle heure d'un événement, ou ``None`` pour
                la retirer. Par défaut, l'heure ne change pas.

        Returns:
            L'entrée modifiée.

        Raises:
            EntryNotFoundError: si l'entrée n'existe pas.
            EmptyNameError: si le nouveau nom est vide.
            InvalidDateError: si une heure est donnée pour une entrée qui
                n'est pas un événement, ou n'est pas un objet ``time``.
        """
        entry = self.find_entry(entry_id)
        if event_time is not KEEP:
            if not isinstance(entry, Event):
                logger.error("Heure refusée : %s n'est pas un événement",
                             entry_id)
                raise InvalidDateError("Seul un événement a une heure.")
            if event_time is not None and not isinstance(event_time, time):
                raise InvalidDateError(
                    "L'heure de l'événement doit être un objet time."
                )
        # Le nom est vérifié en premier : s'il est vide, rien ne change.
        if name is not None:
            entry.name = name
        if description is not None:
            entry.description = description.strip()
        if signifier is not None:
            entry.signifier = signifier
        if event_time is not KEEP:
            entry.event_time = event_time
        logger.info("Entrée modifiée : %s (%s)", entry.name, entry.id)
        return entry

    # ------------------------------------------------------------------
    # Cycle de vie des tâches
    # ------------------------------------------------------------------

    def _get_task(self, entry_id: str) -> Task:
        """Retourne une tâche à partir de son identifiant.

        Args:
            entry_id: identifiant de la tâche.

        Returns:
            La tâche correspondante.

        Raises:
            EntryNotFoundError: si l'entrée n'existe pas.
            InvalidStateTransitionError: si l'entrée n'est pas une tâche.
                Un événement ou une note n'a pas d'état.
        """
        entry = self.find_entry(entry_id)
        if not isinstance(entry, Task):
            logger.error(
                "Changement d'état refusé : %s n'est pas une tâche", entry_id
            )
            raise InvalidStateTransitionError(
                "Seule une tâche peut changer d'état."
            )
        return entry

    def complete_task(self, task_id: str) -> None:
        """Marque une tâche comme terminée.

        Args:
            task_id: identifiant de la tâche.

        Raises:
            EntryNotFoundError: si l'entrée n'existe pas.
            InvalidStateTransitionError: si l'entrée n'est pas une tâche à
                faire.
        """
        self._get_task(task_id).complete()
        logger.info("Tâche terminée : %s", task_id)

    def cancel_task(self, task_id: str) -> None:
        """Abandonne une tâche.

        Args:
            task_id: identifiant de la tâche.

        Raises:
            EntryNotFoundError: si l'entrée n'existe pas.
            InvalidStateTransitionError: si l'entrée n'est pas une tâche à
                faire.
        """
        self._get_task(task_id).cancel()
        logger.info("Tâche abandonnée : %s", task_id)

    def reopen_task(self, task_id: str) -> None:
        """Remet à faire une tâche terminée ou abandonnée.

        Args:
            task_id: identifiant de la tâche.

        Raises:
            EntryNotFoundError: si l'entrée n'existe pas.
            InvalidStateTransitionError: si l'entrée n'est pas une tâche
                terminée ou abandonnée.
        """
        self._get_task(task_id).reopen()
        logger.info("Tâche rouverte : %s", task_id)

    # ------------------------------------------------------------------
    # Migration et planification
    # ------------------------------------------------------------------

    def migrate_task(self, task_id: str, target_date: date) -> Task:
        """Migre une tâche vers un jour ultérieur.

        La tâche d'origine passe à l'état ``MIGRATED`` et une copie à
        faire est créée dans le Daily Log d'arrivée.

        Args:
            task_id: identifiant de la tâche à migrer.
            target_date: jour d'arrivée, postérieur à la date de la tâche.

        Returns:
            La copie créée dans le Daily Log d'arrivée.

        Raises:
            EntryNotFoundError: si l'entrée n'existe pas.
            InvalidStateTransitionError: si l'entrée n'est pas une tâche à
                faire.
            InvalidDateError: si ``target_date`` n'est pas postérieure à
                la date de la tâche.
        """
        task = self._get_task(task_id)
        # Les dates sont vérifiées avant de toucher à l'état : en cas
        # d'erreur, la tâche d'origine reste intacte.
        if not isinstance(target_date, date) or target_date <= task.log_date:
            logger.error(
                "Migration refusée pour %s : date %s", task_id, target_date
            )
            raise InvalidDateError(
                "La date d'arrivée doit être postérieure à la date de la "
                "tâche."
            )
        task.migrate(target_date.isoformat())
        copy = task.duplicate(target_date)
        self.get_or_create_daily_log(target_date).add_entry(copy)
        logger.info(
            "Tâche %s migrée du %s au %s (copie %s)",
            task_id, task.log_date, target_date, copy.id,
        )
        return copy

    def get_pending_tasks(self, before: date) -> list[Task]:
        """Retourne les tâches restées à faire dans les jours précédents.

        Ce sont les tâches qui auraient dû être migrées, planifiées ou
        abandonnées en fin de journée : la méthode demande de décider du
        sort de chacune.

        Args:
            before: jour de référence, exclu.

        Returns:
            Les tâches à l'état ``TODO`` des Daily Logs antérieurs à
            ``before``, de la plus ancienne à la plus récente.
        """
        return [
            task
            for log in self.daily_logs
            if log.log_date < before
            for task in log.get_todo_tasks()
        ]

    def migrate_pending(self, target_date: date) -> list[Task]:
        """Migre vers un jour toutes les tâches restées ouvertes avant lui.

        C'est le rattrapage du matin : tout ce qui n'a pas été traité les
        jours précédents est reporté au jour indiqué.

        Args:
            target_date: jour d'arrivée.

        Returns:
            Les copies créées dans le Daily Log d'arrivée.
        """
        copies = [
            self.migrate_task(task.id, target_date)
            for task in self.get_pending_tasks(target_date)
        ]
        logger.info(
            "%d tâche(s) en attente migrée(s) au %s", len(copies), target_date
        )
        return copies

    def migrate_task_to_month(
        self, task_id: str, year: int, month: int
    ) -> Task:
        """Migre une tâche vers le Monthly Log d'un mois ultérieur.

        Args:
            task_id: identifiant de la tâche à migrer.
            year: année d'arrivée.
            month: mois d'arrivée, postérieur au mois de la tâche.

        Returns:
            La copie créée dans le Monthly Log d'arrivée, datée du 1er.

        Raises:
            EntryNotFoundError: si l'entrée n'existe pas.
            InvalidStateTransitionError: si l'entrée n'est pas une tâche à
                faire.
            InvalidDateError: si le mois n'existe pas ou n'est pas
                postérieur à celui de la tâche.
        """
        task = self._get_task(task_id)
        self._check_later_month(task, year, month)
        task.migrate(f"{year:04d}-{month:02d}")
        copy = task.duplicate(date(year, month, 1))
        self.get_or_create_monthly_log(year, month).add_entry(copy)
        logger.info(
            "Tâche %s migrée vers le mois %d-%02d (copie %s)",
            task_id, year, month, copy.id,
        )
        return copy

    def migrate_day(self, source_date: date, target_date: date) -> list[Task]:
        """Migre toutes les tâches en cours d'un jour vers un autre jour.

        Args:
            source_date: jour de départ.
            target_date: jour d'arrivée, postérieur au jour de départ.

        Returns:
            Les copies créées dans le Daily Log d'arrivée. La liste est
            vide s'il n'y avait rien à migrer.

        Raises:
            InvalidDateError: si ``target_date`` n'est pas postérieure à
                ``source_date``.
        """
        if target_date <= source_date:
            logger.error(
                "Migration refusée : %s -> %s", source_date, target_date
            )
            raise InvalidDateError(
                "Le jour d'arrivée doit être postérieur au jour de départ."
            )
        return [
            self.migrate_task(task.id, target_date)
            for task in self.get_todo_tasks(source_date)
        ]

    def migrate_month(self, year: int, month: int) -> list[Task]:
        """Migre les tâches en cours d'un mois vers le mois suivant.

        Sont concernées les tâches du Monthly Log et celles de tous les
        Daily Logs du mois.

        Args:
            year: année du mois de départ.
            month: mois de départ, de 1 à 12.

        Returns:
            Les copies créées dans le Monthly Log du mois suivant.

        Raises:
            InvalidDateError: si le mois n'existe pas.
        """
        check_month(year, month)
        todo: list[Task] = []
        if (year, month) in self._monthly_logs:
            todo.extend(self._monthly_logs[(year, month)].get_todo_tasks())
        for log in self.get_daily_logs_of_month(year, month):
            todo.extend(log.get_todo_tasks())

        target_year, target_month = next_month(year, month)
        return [
            self.migrate_task_to_month(task.id, target_year, target_month)
            for task in todo
        ]

    def schedule_task(self, task_id: str, year: int, month: int) -> Task:
        """Planifie une tâche dans le Future Log.

        La tâche d'origine passe à l'état ``SCHEDULED`` et une copie à
        faire est créée dans le Future Log, datée du 1er du mois visé.

        Args:
            task_id: identifiant de la tâche à planifier.
            year: année visée.
            month: mois visé, postérieur au mois de la tâche.

        Returns:
            La copie créée dans le Future Log.

        Raises:
            EntryNotFoundError: si l'entrée n'existe pas.
            InvalidStateTransitionError: si l'entrée n'est pas une tâche à
                faire.
            InvalidDateError: si le mois n'existe pas ou n'est pas
                postérieur à celui de la tâche.
        """
        task = self._get_task(task_id)
        self._check_later_month(task, year, month)
        task.schedule(f"{year:04d}-{month:02d}")
        copy = task.duplicate(date(year, month, 1))
        self._future_log.add_entry(copy)
        logger.info(
            "Tâche %s planifiée pour %d-%02d (copie %s)",
            task_id, year, month, copy.id,
        )
        return copy

    def future_overview(
        self, today: date
    ) -> list[tuple[int, int, list[Entry]]]:
        """Rassemble tout ce qui est prévu pour les mois suivants.

        Sur papier, le Future Log regroupe ce qui concerne les mois à
        venir. Ici, une entrée prévue peut avoir été écrite à trois
        endroits : dans le Future Log, dans la page d'un mois à venir, ou
        directement dans le journal d'un jour futur. Cette vue les réunit.

        Args:
            today: jour de référence ; seuls les mois qui suivent son
                mois sont retenus.

        Returns:
            Pour chaque mois concerné, du plus proche au plus lointain, le
            triplet ``(année, mois, entrées)``. Les entrées sont triées
            par date, puis dans l'ordre du journal.
        """
        current = (today.year, today.month)
        by_month: dict[tuple[int, int], list[Entry]] = {}

        def collect(entries: list[Entry]) -> None:
            for entry in entries:
                key = (entry.log_date.year, entry.log_date.month)
                if key > current:
                    by_month.setdefault(key, []).append(entry)

        collect(self._future_log.entries)
        for monthly in self.monthly_logs:
            collect(monthly.entries)
        for daily in self.daily_logs:
            collect(daily.entries)
        return [
            (year, month, sorted(entries, key=lambda e: e.log_date))
            for (year, month), entries in sorted(by_month.items())
        ]

    def pull_from_future_log(self, year: int, month: int) -> list[Entry]:
        """Verse dans le Monthly Log ce qui était planifié pour un mois.

        À faire quand le mois commence : les entrées quittent le Future
        Log et rejoignent le Monthly Log de ce mois.

        Args:
            year: année du mois qui commence.
            month: mois qui commence, de 1 à 12.

        Returns:
            Les entrées déplacées, éventuellement aucune.

        Raises:
            InvalidDateError: si le mois n'existe pas.
        """
        check_month(year, month)
        moved = self._future_log.entries_for_month(year, month)
        for entry in moved:
            self._future_log.remove_entry(entry.id)
            self.get_or_create_monthly_log(year, month).add_entry(entry)
        logger.info(
            "%d entrée(s) versée(s) du Future Log vers %d-%02d",
            len(moved), year, month,
        )
        return moved

    @staticmethod
    def _check_later_month(task: Task, year: int, month: int) -> None:
        """Vérifie qu'un mois est postérieur à celui d'une tâche.

        Args:
            task: tâche à déplacer.
            year: année d'arrivée.
            month: mois d'arrivée.

        Raises:
            InvalidDateError: si le mois n'existe pas ou n'est pas
                postérieur au mois de la tâche.
        """
        check_month(year, month)
        # Comparer deux tuples (année, mois) compare d'abord l'année,
        # puis le mois.
        if (year, month) <= (task.log_date.year, task.log_date.month):
            logger.error(
                "Mois d'arrivée refusé pour %s : %s-%s", task.id, year, month
            )
            raise InvalidDateError(
                "Le mois d'arrivée doit être postérieur au mois de la "
                "tâche."
            )

    # ------------------------------------------------------------------
    # Index
    # ------------------------------------------------------------------

    def index(self) -> list[IndexLine]:
        """Construit l'index, la table des matières du journal.

        Returns:
            Une ligne par page : le Future Log, les Monthly Logs, les
            Daily Logs puis les collections.
        """
        lines = [
            IndexLine(
                "future", self._future_log.title, "future",
                len(self._future_log),
            )
        ]
        for monthly in self.monthly_logs:
            key = f"{monthly.year:04d}-{monthly.month:02d}"
            lines.append(
                IndexLine("monthly", monthly.title, key, len(monthly))
            )
        for daily in self.daily_logs:
            lines.append(
                IndexLine(
                    "daily", daily.title, daily.log_date.isoformat(),
                    len(daily),
                )
            )
        for collection in self.collections:
            lines.append(
                IndexLine(
                    "collection", collection.title, collection.name,
                    len(collection),
                )
            )
        return lines
