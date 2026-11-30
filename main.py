from datetime import date, time

from enums import Signifier
from event import Event
from exceptions import EmptyNameError, InvalidStateTransitionError
from note import Note
from task import Task


def main() -> None:
    today = date(2026, 11, 24)
    print(f"=== Test des entrées du {today} ===")

    # 1. Création des 3 types d'entrées
    t1 = Task(
        name="Finir l'exercice 4",
        description="Tester Entry, Task, Event et Note",
        log_date=today,
        signifier=Signifier.PRIORITY,
    )
    ev = Event(
        name="Réunion projet BuJo",
        description="Point d'avancement",
        log_date=today,
        event_time=time(14, 30),
    )
    note = Note(
        name="Idée architecture",
        description="Vérifier l'héritage avec Entry",
        log_date=today,
        signifier=Signifier.INSPIRATION,
    )

    print(f"Tâche créée : {t1.name} | ID: {t1.id} | Statut: {t1.status.value}")
    print(f"Événement créé : {ev.name} | Heure: {ev.event_time}")
    print(f"Note créée : {note.name} | Signifiant: {note.signifier.value}")

    # 2. Test des transitions d'état de Task
    t1.complete()
    print(f"Statut après complete() : {t1.status.value}")

    # 3. Vérification des erreurs (exceptions attendues)
    print("\n=== Test des cas d'erreur ===")

    try:
        Task("   ", "Nom vide interdit", today)
    except EmptyNameError as e:
        print(f"[OK] EmptyNameError attrapée : {e}")

    try:
        t1.migrate()  # Impossible car t1 est déjà DONE
    except InvalidStateTransitionError as e:
        print(f"[OK] InvalidStateTransitionError attrapée : {e}")


if __name__ == "__main__":
    main()