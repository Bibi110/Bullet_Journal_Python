"""Interface web du journal, écrite avec Flask.

L'interface ne contient aucune règle métier : chaque page appelle la
bibliothèque ``bujo`` puis affiche le résultat. À chaque requête, le
journal est relu depuis le fichier JSON, et il est réécrit après chaque
modification. Le serveur ne garde donc rien en mémoire entre deux
requêtes.

Variables d'environnement reconnues :

* ``BUJO_DATA`` : chemin du fichier JSON (défaut ``data/journal.json``) ;
* ``BUJO_LOG_DIR`` : dossier des fichiers de log ;
* ``BUJO_SECRET_KEY`` : clé qui signe les messages affichés après une
  action ;
* ``BUJO_HOST`` et ``BUJO_PORT`` : adresse et port d'écoute de
  :func:`main`.
"""

import calendar
import mimetypes
import os
import secrets
from datetime import date, time, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from flask import (
    Blueprint,
    Flask,
    Response,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.datastructures import MultiDict
from werkzeug.wrappers import Response as BaseResponse

from bujo.display.markdown import log_to_markdown, month_to_markdown
from bujo.exceptions import BujoError, InvalidDateError
from bujo.journal.collection import Collection
from bujo.journal.daily_log import DailyLog
from bujo.journal.journal import BulletJournal
from bujo.journal.log import Log
from bujo.journal.monthly_log import (
    MONTH_NAMES,
    MonthlyLog,
    check_month,
    next_month,
)
from bujo.logging_config import setup_logging
from bujo.models.entry import Entry
from bujo.models.enums import Signifier, TaskStatus
from bujo.models.event import Event
from bujo.models.note import Note
from bujo.models.task import Task
from bujo.quick import parse_quick_entry
from bujo.search import search
from bujo.storage.json_storage import load_journal, save_journal
from bujo.web.network import local_ip, qr_svg

DAY_NAMES: tuple[str, ...] = (
    "Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche",
)
ENTRY_TYPES: dict[str, type[Entry]] = {
    "task": Task,
    "event": Event,
    "note": Note,
}
STATUS_LABELS: dict[str, str] = {
    "TODO": "À faire",
    "DONE": "Terminée",
    "MIGRATED": "Migrée",
    "SCHEDULED": "Planifiée",
    "CANCELLED": "Abandonnée",
}

bp = Blueprint("web", __name__)

# Type du fichier qui permet d'ajouter le journal à l'écran d'accueil d'un
# téléphone ; Python ne le connaît pas toujours.
mimetypes.add_type("application/manifest+json", ".webmanifest")


# ----------------------------------------------------------------------
# Lecture et écriture du journal
# ----------------------------------------------------------------------

def read_journal() -> BulletJournal:
    """Charge le journal depuis le fichier de données.

    Returns:
        Le journal sauvegardé, ou un journal vide si le fichier n'existe
        pas encore.

    Raises:
        StorageError: si le fichier existe mais est illisible.
    """
    path: Path = current_app.config["DATA_PATH"]
    if not path.exists():
        return BulletJournal()
    return load_journal(path)


def write_journal(journal: BulletJournal) -> None:
    """Sauvegarde le journal dans le fichier de données.

    Args:
        journal: journal à sauvegarder.

    Raises:
        StorageError: si le fichier ne peut pas être écrit.
    """
    save_journal(journal, current_app.config["DATA_PATH"])


# ----------------------------------------------------------------------
# Lecture des saisies
# ----------------------------------------------------------------------

def parse_day(text: str) -> date:
    """Convertit un texte ``AAAA-MM-JJ`` en date.

    Args:
        text: texte saisi ou lu dans l'adresse de la page.

    Returns:
        La date correspondante.

    Raises:
        InvalidDateError: si le texte n'est pas une date valide.
    """
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError) as error:
        raise InvalidDateError(f"Date invalide : {text!r}.") from error


def parse_month(text: str) -> tuple[int, int]:
    """Convertit un texte ``AAAA-MM`` en couple (année, mois).

    Args:
        text: texte saisi ou lu dans l'adresse de la page.

    Returns:
        Le couple ``(année, mois)``.

    Raises:
        InvalidDateError: si le texte ne désigne pas un mois réel.
    """
    try:
        year_text, month_text = text.split("-")
        year, month = int(year_text), int(month_text)
    except (AttributeError, ValueError) as error:
        raise InvalidDateError(f"Mois invalide : {text!r}.") from error
    check_month(year, month)
    return year, month


def day_or_month(text: str) -> date:
    """Lit un jour (``AAAA-MM-JJ``) ou un mois (``AAAA-MM``).

    Args:
        text: texte du formulaire.

    Returns:
        Le jour, ou le 1er du mois : par convention, une entrée « sans
        jour précis » est datée du 1er.

    Raises:
        InvalidDateError: si le texte n'est ni un jour ni un mois valide.
    """
    if len(text) == 10:
        return parse_day(text)
    year, month_number = parse_month(text)
    return date(year, month_number, 1)


def refuse_past(day: date) -> None:
    """Refuse d'écrire à une date passée.

    Le journal se tient au fil de l'eau : on peut relire et corriger le
    passé, pas y ajouter.

    Args:
        day: date visée.

    Raises:
        InvalidDateError: si ``day`` est avant aujourd'hui.
    """
    if day < date.today():
        raise InvalidDateError(
            "On ne peut plus rien ajouter à une date passée."
        )


def is_past_entry(journal: BulletJournal, entry_id: str) -> bool:
    """Indique si une entrée appartient à une page passée.

    Args:
        journal: journal qui contient l'entrée.
        entry_id: identifiant de l'entrée.

    Returns:
        ``True`` pour un jour passé ou un mois passé. Les collections et
        le Future Log ne sont jamais « passés ».
    """
    log = journal.find_log_of(entry_id)
    today_date = date.today()
    if isinstance(log, DailyLog):
        return log.log_date < today_date
    if isinstance(log, MonthlyLog):
        return (log.year, log.month) < (today_date.year, today_date.month)
    return False


def planned_date(where: str, key: str) -> date:
    """Date d'une entrée ajoutée depuis la page Mois ou Futur.

    Le champ ``day`` du formulaire, s'il est rempli, donne un jour
    précis ; sinon ``key`` donne le jour choisi ou le mois entier.

    Args:
        where: ``month`` (mois en cours) ou ``future`` (mois suivants).
        key: jour (``AAAA-MM-JJ``) ou mois (``AAAA-MM``) de la page.

    Returns:
        La date de l'entrée.

    Raises:
        InvalidDateError: si la date est invalide, si un jour choisi sur
            la page Mois n'est pas dans ce mois, ou si un jour choisi
            dans le Future Log n'est pas dans un mois suivant.
    """
    page_date = day_or_month(key)
    today_date = date.today()
    if (page_date.year, page_date.month) < (
        today_date.year, today_date.month
    ):
        refuse_past(page_date)
    day_text = request.form.get("day", "").strip()
    if not day_text:
        if len(key) == 10:
            refuse_past(page_date)
        return page_date
    chosen = parse_day(day_text)
    refuse_past(chosen)
    if where == "month":
        if (chosen.year, chosen.month) != (page_date.year, page_date.month):
            raise InvalidDateError(
                "Ce jour n'est pas dans ce mois : note-le dans le Future Log."
            )
    else:
        today_date = date.today()
        if (chosen.year, chosen.month) <= (today_date.year, today_date.month):
            raise InvalidDateError(
                "Pour le mois en cours, note-le dans la page Mois."
            )
    return chosen


def month_key(year: int, month: int) -> str:
    """Écrit un mois sous la forme ``AAAA-MM``.

    Args:
        year: année.
        month: mois, de 1 à 12.

    Returns:
        Le texte utilisé dans les adresses et les formulaires.
    """
    return f"{year:04d}-{month:02d}"


def entry_from_form(form: MultiDict[str, str], log_date: date) -> Entry:
    """Construit une entrée à partir du formulaire d'ajout.

    Le nom accepte la saisie rapide du rapid logging (voir
    :mod:`bujo.quick`) : ``- texte`` pour une note, ``o 14:30 texte``
    pour un événement, ``*`` ou ``!`` en tête pour un signifiant. Ce qui
    est écrit dans le nom l'emporte sur les boutons du formulaire.

    Args:
        form: champs du formulaire : ``type`` (``task``, ``event`` ou
            ``note``), ``name``, ``description``, ``signifier`` et, pour
            un événement, ``time`` au format ``HH:MM``.
        log_date: date du log dans lequel l'entrée sera rangée.

    Returns:
        La tâche, l'événement ou la note décrit par le formulaire.

    Raises:
        EmptyNameError: si le nom est vide.
        InvalidDateError: si l'heure saisie est invalide.
    """
    quick = parse_quick_entry(form.get("name", ""))
    name = quick.name
    description = form.get("description", "").strip()
    signifier = quick.signifier
    if signifier is None:
        signifier = Signifier.__members__.get(
            form.get("signifier", ""), Signifier.NONE
        )

    kind = quick.kind or form.get("type", "task")
    if kind == "event":
        event_time = quick.event_time
        time_text = form.get("time", "").strip()
        if event_time is None and time_text:
            try:
                event_time = time.fromisoformat(time_text)
            except ValueError as error:
                raise InvalidDateError(
                    f"Heure invalide : {time_text!r}."
                ) from error
        return Event(name, description, log_date, event_time, signifier)
    if kind == "note":
        return Note(name, description, log_date, signifier)
    return Task(name, description, log_date, signifier)


def edit_from_form(
    journal: BulletJournal, entry_id: str, form: MultiDict[str, str]
) -> Entry:
    """Applique le formulaire de modification à une entrée.

    Le type change d'abord (champ ``type``), puis le titre et la
    description. Sur une entrée d'une page passée, on ne corrige que le
    titre, la description et le type ; ailleurs, le signifiant et, pour un
    événement, l'heure se modifient aussi.

    Args:
        journal: journal qui contient l'entrée.
        entry_id: identifiant de l'entrée.
        form: champs ``type``, ``name``, ``description``, ``signifier``
            et, pour un événement, ``time`` (vide pour retirer l'heure).

    Returns:
        L'entrée modifiée.

    Raises:
        EntryNotFoundError: si l'entrée n'existe pas.
        EmptyNameError: si le nom est vide.
        InvalidDateError: si l'heure est invalide.
        InvalidStateTransitionError: si l'on change le type d'une tâche
            qui n'est plus à faire.
    """
    past = is_past_entry(journal, entry_id)
    kind = form.get("type", "")
    if kind in ENTRY_TYPES:
        journal.change_type(entry_id, kind)
    entry = journal.find_entry(entry_id)
    changes: dict[str, Any] = {
        "name": form.get("name", ""),
        "description": form.get("description", ""),
    }
    if not past:
        changes["signifier"] = Signifier.__members__.get(
            form.get("signifier", ""), Signifier.NONE
        )
        if isinstance(entry, Event) and "time" in form:
            time_text = form["time"].strip()
            try:
                changes["event_time"] = (
                    time.fromisoformat(time_text) if time_text else None
                )
            except ValueError as error:
                raise InvalidDateError(
                    f"Heure invalide : {time_text!r}."
                ) from error
    return journal.edit_entry(entry_id, **changes)


def next_url() -> str:
    """Retourne l'adresse de la page à afficher après une action.

    Chaque formulaire transmet la page d'où il vient dans le champ caché
    ``next``. Seules les adresses internes au site sont acceptées, pour
    qu'un lien piégé ne puisse pas renvoyer l'utilisateur vers un autre
    site.

    Returns:
        L'adresse demandée si elle est interne, sinon la page du jour.
    """
    target = request.form.get("next", "")
    if target.startswith("/") and not target.startswith(("//", "/\\")):
        return target
    return url_for("web.today")


def log_url(log: Log) -> str:
    """Retourne l'adresse de la page qui affiche un log.

    Args:
        log: Daily Log, Monthly Log, Future Log ou collection.

    Returns:
        L'adresse de la page correspondante.
    """
    if isinstance(log, DailyLog):
        return url_for("web.day", day=log.log_date.isoformat())
    if isinstance(log, MonthlyLog):
        return url_for("web.month", key=month_key(log.year, log.month))
    if isinstance(log, Collection):
        return url_for("web.collection", name=log.name)
    return url_for("web.future")


# ----------------------------------------------------------------------
# Pages
# ----------------------------------------------------------------------

@bp.before_app_request
def reject_foreign_forms() -> None:
    """Refuse les formulaires envoyés depuis un autre site.

    Sans cette vérification, une page piégée ouverte dans le navigateur
    pourrait envoyer un formulaire au journal à l'insu de l'utilisateur.
    Les navigateurs indiquent l'origine d'un formulaire dans l'en-tête
    ``Origin`` : si elle ne correspond pas au site, la requête est
    refusée.

    Raises:
        Forbidden: erreur HTTP 403 si l'origine est étrangère.
    """
    if request.method != "POST":
        return
    origin = request.headers.get("Origin")
    if origin and urlsplit(origin).netloc != request.host:
        current_app.logger.warning("Formulaire refusé, origine %s", origin)
        abort(403)


def day_after(entry: Entry) -> str:
    """Propose un jour d'arrivée pour migrer une entrée.

    Args:
        entry: entrée à migrer.

    Returns:
        Au format ``AAAA-MM-JJ``, le lendemain du jour de l'entrée ou
        demain, selon la date la plus tardive.
    """
    latest = max(entry.log_date, date.today())
    return (latest + timedelta(days=1)).isoformat()


def month_after(entry: Entry) -> str:
    """Propose un mois d'arrivée pour planifier une entrée.

    Args:
        entry: entrée à planifier.

    Returns:
        Au format ``AAAA-MM``, le mois qui suit celui de l'entrée ou le
        mois prochain, selon le plus tardif.
    """
    latest = max(entry.log_date, date.today())
    return month_key(*next_month(latest.year, latest.month))


def entry_state(entry: Entry) -> str:
    """Donne l'état d'une entrée sous forme de mot-clé pour l'affichage.

    Args:
        entry: entrée à décrire.

    Returns:
        Pour une tâche, son état en minuscules (``"todo"``, ``"done"``,
        ``"migrated"``, ``"scheduled"``, ``"cancelled"``) ; sinon le type
        d'entrée (``"event"`` ou ``"note"``).
    """
    if isinstance(entry, Task):
        return entry.status.name.lower()
    return entry.KIND


def destination_label(task: Task) -> str:
    """Décrit en clair où une tâche a été reportée.

    Args:
        task: tâche migrée ou planifiée.

    Returns:
        ``"→ 03/12"`` pour un jour, ``"→ mars 2027"`` pour un mois, ou une
        chaîne vide si la destination est inconnue.
    """
    target = task.destination or ""
    if len(target) == 10:
        return f"→ {short_day(target)}"
    if len(target) == 7:
        year, month_number = target.split("-")
        return f"→ {MONTH_NAMES[int(month_number) - 1].lower()} {year}"
    return ""


def short_day(text: str) -> str:
    """Raccourcit une date ``AAAA-MM-JJ`` en ``JJ/MM``.

    Args:
        text: date au format ISO.

    Returns:
        La date courte affichée sur les boutons.
    """
    return f"{text[8:10]}/{text[5:7]}"


def task_progress(tasks: list[Task]) -> dict[str, Any]:
    """Résume l'avancement d'une liste de tâches.

    Les tâches migrées et planifiées ne comptent pas : elles continuent
    leur vie ailleurs. Les tâches abandonnées non plus.

    Args:
        tasks: tâches d'un jour ou d'un mois.

    Returns:
        ``done`` (tâches terminées), ``total`` (terminées et à faire) et
        ``states`` (l'état de chaque tâche, pour la barre segmentée).
    """
    counted = [
        task for task in tasks
        if task.status in (TaskStatus.DONE, TaskStatus.TODO)
    ]
    done = sum(1 for task in counted if task.status == TaskStatus.DONE)
    # Les tâches terminées d'abord : la barre se remplit de gauche à
    # droite.
    states = ["done"] * done + ["todo"] * (len(counted) - done)
    return {"done": done, "total": len(counted), "states": states}


def month_weeks(
    journal: BulletJournal,
    year: int,
    month_number: int,
    planned: list[Entry] | None = None,
) -> list[list[dict[str, Any]]]:
    """Construit le calendrier d'un mois, semaine par semaine.

    Args:
        journal: journal à afficher.
        year: année.
        month_number: mois, de 1 à 12.
        planned: entrées notées pour un jour précis ailleurs que dans le
            journal de ce jour (Monthly Log, Future Log). Celles datées
            du 1er sont ignorées : par convention, le 1er désigne une
            entrée « sans jour précis ».

    Returns:
        Une liste de semaines de sept jours, du lundi au dimanche. Chaque
        jour est un dictionnaire : ``date``, ``in_month`` (le jour
        appartient au mois), ``count`` (nombre d'entrées), ``todo``
        (tâches à faire) et ``marks`` (l'état de chaque entrée, voir
        :func:`entry_state`). Les jours des mois voisins complètent la
        première et la dernière semaine.
    """
    entries_by_day: dict[date, list[Entry]] = {
        daily.log_date: list(daily.entries) for daily in journal.daily_logs
    }
    for entry in planned or []:
        if entry.log_date.day != 1:
            entries_by_day.setdefault(entry.log_date, []).append(entry)
    weeks = []
    for week_dates in calendar.Calendar().monthdatescalendar(
        year, month_number
    ):
        week = []
        for cell_date in week_dates:
            entries = entries_by_day.get(cell_date, [])
            week.append({
                "date": cell_date,
                "in_month": cell_date.month == month_number,
                "count": len(entries),
                "todo": sum(
                    1 for entry in entries
                    if isinstance(entry, Task)
                    and entry.status == TaskStatus.TODO
                ),
                "marks": [entry_state(entry) for entry in entries],
            })
        weeks.append(week)
    return weeks


def day_label(day: date) -> str:
    """Écrit un jour en toutes lettres : « jeudi 14 janvier ».

    Args:
        day: jour à écrire.

    Returns:
        Le jour de la semaine, le numéro et le mois, en minuscules.
    """
    return (
        f"{DAY_NAMES[day.weekday()].lower()} {day.day} "
        f"{MONTH_NAMES[day.month - 1].lower()}"
    )


def selected_day(year: int, month_number: int) -> date | None:
    """Lit le jour choisi dans le calendrier (paramètre ``day``).

    Args:
        year: année du calendrier affiché.
        month_number: mois du calendrier affiché.

    Returns:
        Le jour choisi s'il est valide, à partir d'aujourd'hui et dans le
        mois affiché ; sinon ``None``.
    """
    text = request.args.get("day", "")
    try:
        chosen = date.fromisoformat(text)
    except ValueError:
        return None
    if (chosen.year, chosen.month) != (year, month_number):
        return None
    if chosen < date.today():
        return None
    return chosen


def upcoming_entries(
    journal: BulletJournal, after: date, limit: int = 5
) -> list[dict[str, Any]]:
    """Liste ce qui arrive après un jour donné.

    Sont retenus les événements et les tâches à faire des jours suivants
    (jusqu'à 60 jours), puis les entrées du Future Log des mois suivants.

    Args:
        journal: journal à consulter.
        after: jour de référence, exclu.
        limit: nombre maximal de lignes.

    Returns:
        Des dictionnaires ``label`` (jour ou mois, en clair), ``entry`` et
        ``url`` (page où se trouve l'entrée), du plus proche au plus
        lointain.
    """
    horizon = after + timedelta(days=60)
    items: list[dict[str, Any]] = []
    for daily in journal.daily_logs:
        if not after < daily.log_date <= horizon:
            continue
        for entry in daily.entries:
            if isinstance(entry, Event) or (
                isinstance(entry, Task) and entry.status == TaskStatus.TODO
            ):
                label = (
                    f"{DAY_NAMES[daily.log_date.weekday()][:3]} "
                    f"{daily.log_date.day}"
                )
                items.append({
                    "label": label,
                    "entry": entry,
                    "url": url_for(
                        "web.day", day=daily.log_date.isoformat()
                    ),
                })
    for year, month_number in journal.future_log.months():
        if (year, month_number) <= (after.year, after.month):
            continue
        for entry in journal.future_log.entries_for_month(
            year, month_number
        ):
            items.append({
                "label": MONTH_NAMES[month_number - 1],
                "entry": entry,
                "url": url_for("web.future"),
            })
    return items[:limit]


def week_summary(journal: BulletJournal, monday: date) -> dict[str, int]:
    """Compte ce qui a été fait d'une semaine.

    Args:
        journal: journal à consulter.
        monday: lundi de la semaine.

    Returns:
        ``done`` (tâches terminées), ``moved`` (tâches migrées ou
        planifiées) et ``cancelled`` (tâches abandonnées).
    """
    summary = {"done": 0, "moved": 0, "cancelled": 0}
    for daily in journal.daily_logs:
        if not monday <= daily.log_date < monday + timedelta(days=7):
            continue
        for task in daily.get_tasks():
            if task.status == TaskStatus.DONE:
                summary["done"] += 1
            elif task.status in (TaskStatus.MIGRATED, TaskStatus.SCHEDULED):
                summary["moved"] += 1
            elif task.status == TaskStatus.CANCELLED:
                summary["cancelled"] += 1
    return summary


@bp.app_context_processor
def template_globals() -> dict[str, Any]:
    """Fournit à tous les gabarits les valeurs dont ils ont besoin.

    Returns:
        Les noms des jours et des mois, les libellés des états, la date
        du jour, le mois courant, le mois prochain, l'adresse de la page
        affichée et les fonctions qui proposent une date d'arrivée.
    """
    today_date = date.today()
    following = next_month(today_date.year, today_date.month)
    return {
        "DAY_NAMES": DAY_NAMES,
        "MONTH_NAMES": MONTH_NAMES,
        "STATUS_LABELS": STATUS_LABELS,
        "today_date": today_date,
        "current_month": month_key(today_date.year, today_date.month),
        "following_month": month_key(*following),
        # Adresse de la page affichée : les formulaires la renvoient dans
        # le champ « next » pour y revenir après l'action.
        "here": request.full_path.rstrip("?"),
        "day_after": day_after,
        "month_after": month_after,
        "entry_state": entry_state,
        "short_day": short_day,
        "destination_label": destination_label,
    }


@bp.route("/")
def today() -> BaseResponse:
    """Redirige vers la page du jour."""
    return redirect(url_for("web.day", day=date.today().isoformat()))


@bp.route("/day/<day>")
def day(day: str) -> str | BaseResponse:
    """Affiche le Daily Log d'un jour.

    Le Daily Log est le journal du jour, « rempli au fil de l'eau » : on
    y écrit aujourd'hui, et l'on peut relire les jours passés. Un jour
    futur ne s'écrit pas ici : l'adresse renvoie vers la page Mois (jour
    du mois en cours) ou Futur (mois suivants), jour sélectionné.

    Args:
        day: jour demandé, au format ``AAAA-MM-JJ``.

    Returns:
        La page HTML du jour, ou une redirection pour un jour futur.
    """
    current = parse_day(day)
    today_date = date.today()
    if current > today_date:
        key = month_key(current.year, current.month)
        this_month = (today_date.year, today_date.month)
        if (current.year, current.month) == this_month:
            return redirect(
                url_for("web.month", key=key, day=current.isoformat())
            )
        return redirect(
            url_for("web.future", month=key, day=current.isoformat())
        )

    journal = read_journal()
    log = journal.get_or_create_daily_log(current)
    monday = current - timedelta(days=current.weekday())

    # Les tâches restées ouvertes les jours précédents ne sont proposées
    # qu'aujourd'hui : on rattrape le passé, on ne le réécrit pas.
    pending = []
    if current == today_date:
        pending = journal.get_pending_tasks(current)

    # Ce que la page Mois avait noté pour ce jour.
    planned = []
    if current == today_date:
        for monthly in journal.monthly_logs:
            if (monthly.year, monthly.month) == (current.year, current.month):
                planned = [
                    entry for entry in monthly.entries
                    if entry.log_date == current
                ]

    return render_template(
        "day.html",
        log=log,
        current=current,
        progress=task_progress(log.get_tasks()),
        pending=pending,
        planned=planned,
        upcoming=upcoming_entries(journal, current),
        summary=week_summary(journal, monday),
        # Les tâches se reportent vers demain au plus tôt, jamais dans
        # le passé.
        next_day=max(current, today_date) + timedelta(days=1),
        is_past=current < today_date,
        active="day",
    )


@bp.route("/month/<key>")
def month(key: str) -> str | BaseResponse:
    """Affiche le Monthly Log d'un mois et son calendrier.

    Args:
        key: mois demandé, au format ``AAAA-MM``.

    Returns:
        La page HTML du mois.
    """
    year, month_number = parse_month(key)
    today_date = date.today()
    # Les mois suivants se préparent dans le Future Log.
    if (year, month_number) > (today_date.year, today_date.month):
        return redirect(url_for("web.future", month=key))

    journal = read_journal()
    log = journal.get_or_create_monthly_log(year, month_number)
    chosen = selected_day(year, month_number)

    weeks = month_weeks(journal, year, month_number, log.entries)
    for week in weeks:
        for cell in week:
            cell["selected"] = cell["date"] == chosen
            if cell["date"] <= today_date:
                cell["url"] = url_for(
                    "web.day", day=cell["date"].isoformat()
                )
            elif cell["in_month"]:
                cell["url"] = url_for(
                    "web.month", key=key, day=cell["date"].isoformat()
                ) + "#ajout"
            else:
                cell["url"] = None

    month_tasks = list(log.get_tasks())
    for daily in journal.get_daily_logs_of_month(year, month_number):
        month_tasks.extend(daily.get_tasks())

    following = next_month(year, month_number)
    return render_template(
        "month.html",
        log=log,
        key=key,
        weeks=weeks,
        progress=task_progress(month_tasks),
        planned=journal.future_log.entries_for_month(year, month_number),
        next_key=month_key(*following),
        next_title=f"{MONTH_NAMES[following[1] - 1]} {following[0]}",
        chosen=chosen,
        chosen_label=day_label(chosen) if chosen else "",
        is_past=(year, month_number) < (today_date.year, today_date.month),
        # Un jour se note à partir d'aujourd'hui, dans ce mois.
        day_min=max(today_date, date(year, month_number, 1)).isoformat(),
        day_max=(
            date(*following, 1) - timedelta(days=1)
        ).isoformat(),
        active="month",
    )


@bp.route("/future")
def future() -> str:
    """Affiche le Future Log : calendrier des mois suivants et prévisions.

    Le paramètre ``month`` (``AAAA-MM``) choisit le mois du calendrier,
    par défaut le mois prochain ; ``day`` (``AAAA-MM-JJ``) y choisit un
    jour. La ligne d'ajout écrit dans le Future Log, à ce jour ou au mois
    entier. En dessous, tout ce qui est prévu pour les mois suivants (voir
    :meth:`BulletJournal.future_overview`) : les entrées posées sur un jour
    précis portent ce jour.

    Returns:
        La page HTML du Future Log.
    """
    today_date = date.today()
    current = (today_date.year, today_date.month)
    year, month_number = next_month(*current)
    try:
        asked = parse_month(request.args.get("month", ""))
        if asked > current:
            year, month_number = asked
    except InvalidDateError:
        pass
    key = month_key(year, month_number)
    chosen = selected_day(year, month_number)

    journal = read_journal()
    planned = list(journal.future_log.entries_for_month(year, month_number))
    for monthly in journal.monthly_logs:
        if (monthly.year, monthly.month) == (year, month_number):
            planned.extend(monthly.entries)
    weeks = month_weeks(journal, year, month_number, planned)
    for week in weeks:
        for cell in week:
            cell["selected"] = cell["date"] == chosen
            cell["url"] = None
            if cell["in_month"]:
                cell["url"] = url_for(
                    "web.future", month=key, day=cell["date"].isoformat()
                ) + "#ajout"

    previous = (year, month_number - 1) if month_number > 1 else (year - 1, 12)
    day_ids = {
        entry.id for daily in journal.daily_logs for entry in daily.entries
    }
    groups = []
    days = {}
    for group_year, group_month, entries in journal.future_overview(
        today_date
    ):
        groups.append({
            "key": month_key(group_year, group_month),
            "title": f"{MONTH_NAMES[group_month - 1]} {group_year}",
            "entries": entries,
        })
        for entry in entries:
            # Une entrée datée d'un jour précis l'indique (le 1er désigne
            # « sans jour précis », sauf dans le journal d'un jour).
            if entry.id in day_ids or entry.log_date.day != 1:
                days[entry.id] = {
                    "label": day_label(entry.log_date),
                    "url": url_for(
                        "web.future",
                        month=month_key(group_year, group_month),
                        day=entry.log_date.isoformat(),
                    ),
                }
    return render_template(
        "future.html",
        key=key,
        title=f"{MONTH_NAMES[month_number - 1]} {year}",
        weeks=weeks,
        chosen=chosen,
        chosen_label=day_label(chosen) if chosen else "",
        # Le Future Log commence au mois prochain.
        day_min=date(*next_month(*current), 1).isoformat(),
        previous_key=month_key(*previous) if previous > current else None,
        next_key=month_key(*next_month(year, month_number)),
        groups=groups,
        days=days,
        active="future",
    )


@bp.route("/collections")
def collections() -> str:
    """Affiche la liste des collections.

    Returns:
        La page HTML des collections.
    """
    journal = read_journal()
    return render_template(
        "collections.html",
        collections=journal.collections,
        active="collections",
    )


@bp.route("/collections/<path:name>")
def collection(name: str) -> str:
    """Affiche une collection.

    Args:
        name: nom de la collection.

    Returns:
        La page HTML de la collection.

    Raises:
        LogNotFoundError: si la collection n'existe pas.
    """
    journal = read_journal()
    return render_template(
        "collection.html",
        log=journal.get_collection(name),
        active="collections",
    )


@bp.route("/index")
def index() -> str:
    """Affiche l'index, la table des matières du journal.

    Returns:
        La page HTML de l'index.
    """
    journal = read_journal()
    lines = []
    for line in journal.index():
        if line.kind == "daily":
            url = url_for("web.day", day=line.key)
        elif line.kind == "monthly":
            url = url_for("web.month", key=line.key)
        elif line.kind == "collection":
            url = url_for("web.collection", name=line.key)
        else:
            url = url_for("web.future")
        lines.append({"line": line, "url": url})
    return render_template("index.html", lines=lines, active="index")


@bp.route("/phone")
def phone() -> str:
    """Affiche l'adresse et le QR code pour ouvrir le journal ailleurs.

    L'adresse utilise l'IP de l'ordinateur sur le réseau local et le
    port de la page actuelle, pour qu'un téléphone du même Wi-Fi puisse
    l'ouvrir directement en scannant le QR code.

    Returns:
        La page HTML d'accès depuis un téléphone ou une tablette.
    """
    port = request.host.rpartition(":")[2] if ":" in request.host else "80"
    address = f"http://{local_ip()}:{port}/"
    return render_template(
        "phone.html",
        address=address,
        qr=qr_svg(address),
        reachable=current_app.config["LISTENS_ON_NETWORK"],
        active="phone",
    )


@bp.route("/search")
def search_page() -> str:
    """Affiche le formulaire de recherche et ses résultats.

    Les critères sont lus dans l'adresse : ``q`` (mot-clé), ``type``,
    ``signifier``, ``status``, ``start`` et ``end``.

    Returns:
        La page HTML de recherche.
    """
    args = request.args
    start = parse_day(args["start"]) if args.get("start") else None
    end = parse_day(args["end"]) if args.get("end") else None
    signifier = None
    if args.get("signifier") in Signifier.__members__:
        signifier = Signifier[args["signifier"]]
    status = None
    if args.get("status") in TaskStatus.__members__:
        status = TaskStatus[args["status"]]

    results = []
    # La recherche n'est lancée que si le formulaire a été envoyé.
    if args:
        journal = read_journal()
        found = search(
            journal,
            entry_type=ENTRY_TYPES.get(args.get("type", "")),
            signifier=signifier,
            status=status,
            start=start,
            end=end,
            keyword=args.get("q"),
        )
        for entry in found:
            log = journal.find_log_of(entry.id)
            results.append({
                "entry": entry,
                "title": log.title,
                "url": log_url(log),
            })
    return render_template(
        "search.html",
        results=results,
        searched=bool(args),
        active="search",
    )


# ----------------------------------------------------------------------
# Actions
# ----------------------------------------------------------------------

@bp.route("/add/<where>", methods=["POST"])
def add(where: str) -> BaseResponse:
    """Ajoute une entrée à une page du journal.

    Le champ ``key`` du formulaire désigne la page : un jour pour
    ``day`` ; pour ``month`` et ``future``, un jour précis
    (``AAAA-MM-JJ``) ou le mois entier (``AAAA-MM``, l'entrée est alors
    datée du 1er) ; un nom pour ``collection``.

    Args:
        where: nature de la page : ``day``, ``month``, ``future`` ou
            ``collection``.

    Returns:
        Une redirection vers la page d'origine.

    Raises:
        BujoError: si la saisie est invalide.
    """
    key = request.form.get("key", "")
    journal = read_journal()
    if where == "day":
        target = parse_day(key)
        refuse_past(target)
        journal.add_entry(entry_from_form(request.form, target))
    elif where == "month":
        entry = entry_from_form(request.form, planned_date(where, key))
        journal.add_monthly_entry(entry)
    elif where == "future":
        entry = entry_from_form(request.form, planned_date(where, key))
        journal.add_future_entry(entry)
    else:
        entry = entry_from_form(request.form, date.today())
        journal.add_to_collection(key, entry)
    write_journal(journal)
    flash("Entrée ajoutée.")
    return redirect(next_url())


@bp.route("/entry/<entry_id>/<action>", methods=["POST"])
def entry_action(entry_id: str, action: str) -> BaseResponse:
    """Applique une action à une entrée.

    Args:
        entry_id: identifiant de l'entrée.
        action: ``complete``, ``cancel``, ``reopen``, ``delete``,
            ``migrate`` (champ ``target`` : un jour), ``schedule``
            (champ ``target`` : un mois) ou ``edit`` (champs ``name``,
            ``description``, ``signifier`` et, pour un événement,
            ``time``).

    Returns:
        Une redirection vers la page d'origine.

    Raises:
        BujoError: si l'entrée n'existe pas, si la transition est
            interdite ou si la date d'arrivée est invalide.
    """
    journal = read_journal()
    target = request.form.get("target", "")
    if action == "complete":
        journal.complete_task(entry_id)
        message = "Tâche terminée."
    elif action == "cancel":
        journal.cancel_task(entry_id)
        message = "Tâche abandonnée."
    elif action == "reopen":
        journal.reopen_task(entry_id)
        message = "Tâche remise à faire."
    elif action == "migrate":
        target_day = parse_day(target)
        refuse_past(target_day)
        journal.migrate_task(entry_id, target_day)
        message = f"Tâche migrée au {target_day:%d/%m/%Y}."
    elif action == "schedule":
        year, month_number = parse_month(target)
        today_date = date.today()
        if (year, month_number) <= (today_date.year, today_date.month):
            raise InvalidDateError(
                "On planifie pour un mois à venir, pas pour ce mois-ci."
            )
        journal.schedule_task(entry_id, year, month_number)
        message = (
            f"Tâche planifiée pour {MONTH_NAMES[month_number - 1]} {year}."
        )
    elif action == "edit":
        edit_from_form(journal, entry_id, request.form)
        message = "Entrée modifiée."
    else:
        journal.remove_entry(entry_id)
        message = "Entrée supprimée."
    write_journal(journal)
    flash(message)
    return redirect(next_url())


@bp.route("/day/<day>/migrate", methods=["POST"])
def migrate_day(day: str) -> BaseResponse:
    """Migre toutes les tâches en cours d'un jour vers un autre jour.

    Args:
        day: jour de départ, au format ``AAAA-MM-JJ``. Le jour d'arrivée
            est lu dans le champ ``target`` du formulaire.

    Returns:
        Une redirection vers la page d'origine.

    Raises:
        InvalidDateError: si une date est invalide ou si le jour
            d'arrivée n'est pas postérieur au jour de départ.
    """
    journal = read_journal()
    target_day = parse_day(request.form.get("target", ""))
    refuse_past(target_day)
    moved = journal.migrate_day(parse_day(day), target_day)
    write_journal(journal)
    flash(f"{len(moved)} tâche(s) migrée(s) au {target_day:%d/%m/%Y}.")
    return redirect(next_url())


@bp.route("/day/<day>/catch-up", methods=["POST"])
def catch_up(day: str) -> BaseResponse:
    """Reporte à un jour toutes les tâches restées ouvertes avant lui.

    Args:
        day: jour d'arrivée, au format ``AAAA-MM-JJ``.

    Returns:
        Une redirection vers la page d'origine.

    Raises:
        InvalidDateError: si la date est invalide.
    """
    journal = read_journal()
    target_day = parse_day(day)
    refuse_past(target_day)
    moved = journal.migrate_pending(target_day)
    write_journal(journal)
    flash(f"{len(moved)} tâche(s) reportée(s) au {target_day:%d/%m}.")
    return redirect(next_url())


@bp.route("/month/<key>/migrate", methods=["POST"])
def migrate_month(key: str) -> BaseResponse:
    """Migre les tâches en cours d'un mois vers le mois suivant.

    Args:
        key: mois de départ, au format ``AAAA-MM``.

    Returns:
        Une redirection vers la page d'origine.

    Raises:
        InvalidDateError: si le mois est invalide.
    """
    journal = read_journal()
    moved = journal.migrate_month(*parse_month(key))
    write_journal(journal)
    flash(f"{len(moved)} tâche(s) migrée(s) vers le mois suivant.")
    return redirect(next_url())


@bp.route("/month/<key>/pull", methods=["POST"])
def pull_month(key: str) -> BaseResponse:
    """Verse dans un mois ce que le Future Log avait prévu pour lui.

    Args:
        key: mois concerné, au format ``AAAA-MM``.

    Returns:
        Une redirection vers la page d'origine.

    Raises:
        InvalidDateError: si le mois est invalide.
    """
    journal = read_journal()
    moved = journal.pull_from_future_log(*parse_month(key))
    write_journal(journal)
    flash(f"{len(moved)} entrée(s) ajoutée(s) au mois.")
    return redirect(next_url())


@bp.route("/collections/create", methods=["POST"])
def create_collection() -> BaseResponse:
    """Crée une collection à partir du champ ``name`` du formulaire.

    Returns:
        Une redirection vers la page de la collection.

    Raises:
        EmptyNameError: si le nom est vide.
    """
    journal = read_journal()
    created = journal.create_collection(request.form.get("name", ""))
    write_journal(journal)
    return redirect(url_for("web.collection", name=created.name))


@bp.route("/collections/<path:name>/delete", methods=["POST"])
def delete_collection(name: str) -> BaseResponse:
    """Supprime une collection et ses entrées.

    Args:
        name: nom de la collection.

    Returns:
        Une redirection vers la liste des collections.

    Raises:
        LogNotFoundError: si la collection n'existe pas.
    """
    journal = read_journal()
    journal.remove_collection(name)
    write_journal(journal)
    flash(f"Collection « {name} » supprimée.")
    return redirect(url_for("web.collections"))


# ----------------------------------------------------------------------
# Exports
# ----------------------------------------------------------------------

def markdown_download(text: str, filename: str) -> Response:
    """Prépare le téléchargement d'un fichier Markdown.

    Args:
        text: contenu du fichier.
        filename: nom proposé au navigateur.

    Returns:
        La réponse HTTP qui déclenche le téléchargement.
    """
    return Response(
        text,
        mimetype="text/markdown",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )


@bp.route("/export/day/<day>.md")
def export_day(day: str) -> Response:
    """Télécharge le Daily Log d'un jour au format Markdown.

    Args:
        day: jour demandé, au format ``AAAA-MM-JJ``.

    Returns:
        Le fichier Markdown du jour.
    """
    current = parse_day(day)
    log = read_journal().get_or_create_daily_log(current)
    return markdown_download(
        log_to_markdown(log), f"journal-{current.isoformat()}.md"
    )


@bp.route("/export/month/<key>.md")
def export_month(key: str) -> Response:
    """Télécharge un mois entier au format Markdown.

    Args:
        key: mois demandé, au format ``AAAA-MM``.

    Returns:
        Le fichier Markdown du mois.
    """
    year, month_number = parse_month(key)
    text = month_to_markdown(read_journal(), year, month_number)
    return markdown_download(text, f"journal-{key}.md")


# ----------------------------------------------------------------------
# Erreurs et démarrage
# ----------------------------------------------------------------------

@bp.app_errorhandler(BujoError)
def handle_bujo_error(error: BujoError) -> BaseResponse | tuple[str, int]:
    """Transforme une erreur de la bibliothèque en message lisible.

    Après une action (requête POST), l'utilisateur revient sur sa page
    avec le message d'erreur. Pour une page demandée directement, une
    page d'erreur est affichée.

    Args:
        error: erreur levée par la bibliothèque.

    Returns:
        Une redirection, ou la page d'erreur avec le code 404.
    """
    current_app.logger.warning("Erreur affichée : %s", error)
    if request.method == "POST":
        flash(str(error), "error")
        return redirect(next_url())
    return render_template("error.html", message=str(error)), 404


def create_app(
    data_path: str | Path | None = None,
    log_dir: str | Path | None = None,
) -> Flask:
    """Crée et configure l'application web.

    Args:
        data_path: chemin du fichier JSON du journal. Par défaut, la
            variable d'environnement ``BUJO_DATA``, sinon
            ``data/journal.json``.
        log_dir: dossier des fichiers de log. Par défaut, la variable
            d'environnement ``BUJO_LOG_DIR``. Si aucun dossier n'est
            indiqué, les fichiers de log ne sont pas créés.

    Returns:
        L'application Flask prête à être lancée.
    """
    app = Flask(__name__)
    app.config["DATA_PATH"] = Path(
        data_path or os.environ.get("BUJO_DATA", "data/journal.json")
    )
    # La clé signe les messages « flash ». Sans clé fournie, une clé
    # aléatoire est tirée à chaque démarrage.
    app.config["SECRET_KEY"] = os.environ.get(
        "BUJO_SECRET_KEY", secrets.token_hex(32)
    )
    # Indique à la page « Téléphone » si le serveur accepte les connexions
    # venant du réseau : sinon, scanner le QR code ne mènerait nulle part.
    app.config["LISTENS_ON_NETWORK"] = (
        os.environ.get("BUJO_HOST", "127.0.0.1") != "127.0.0.1"
    )
    log_dir = log_dir or os.environ.get("BUJO_LOG_DIR")
    if log_dir:
        setup_logging(log_dir)
    app.register_blueprint(bp)
    return app


def main() -> None:  # pragma: no cover - démarre un serveur bloquant
    """Lance le serveur web.

    C'est la fonction appelée par la commande ``bujo-web``. Le serveur
    utilisé est waitress, adapté à un usage réel, contrairement au
    serveur de développement de Flask.

    Par défaut, le serveur n'écoute que sur la machine locale ; régler
    ``BUJO_HOST=0.0.0.0`` le rend accessible aux autres appareils du
    réseau (téléphone, tablette).
    """
    from waitress import serve

    app = create_app(log_dir=os.environ.get("BUJO_LOG_DIR", "logs"))
    serve(
        app,
        host=os.environ.get("BUJO_HOST", "127.0.0.1"),
        port=int(os.environ.get("BUJO_PORT", "8000")),
    )


if __name__ == "__main__":  # pragma: no cover
    main()
