"""Démonstration de la bibliothèque bujo.

Lancement, depuis la racine du dépôt :

    python main.py

Le script crée un petit journal, montre le cycle de vie des tâches et la
migration, affiche les logs avec les symboles du rapid logging, puis
sauvegarde le journal en JSON et exporte le mois en Markdown. Les actions
sont enregistrées dans ``logs/debug.log`` et les erreurs dans
``logs/errors.log``.
"""

from datetime import date, time

from bujo import (
    BulletJournal,
    EmptyNameError,
    InvalidStateTransitionError,
    Signifier,
    TaskStatus,
    export_markdown,
    load_journal,
    month_to_markdown,
    render_log,
    save_journal,
    search,
    setup_logging,
)


def main() -> None:
    """Déroule la démonstration complète."""
    setup_logging("logs")
    journal = BulletJournal()
    today = date(2026, 11, 24)
    tomorrow = date(2026, 11, 25)

    # 1. Les trois types d'entrées.
    task = journal.add_task(
        "Finir l'exercice 4", "Tester les entrées", today, Signifier.PRIORITY
    )
    journal.add_event("Réunion projet", "Point d'avancement", today,
                      time(14, 30))
    journal.add_note("Idée architecture", "Un dictionnaire par identifiant",
                     today, Signifier.INSPIRATION)
    groceries = journal.add_task("Faire les courses", "", today)

    # 2. Cycle de vie : terminer, migrer, planifier.
    journal.complete_task(groceries.id)
    copy = journal.migrate_task(task.id, tomorrow)
    journal.schedule_task(copy.id, 2027, 1)
    print(render_log(journal.get_daily_log(today)))
    print()
    print(render_log(journal.get_daily_log(tomorrow)))
    print()
    print(render_log(journal.future_log))

    # 3. Les erreurs attendues sont levées et enregistrées.
    print("\n=== Cas d'erreur ===")
    try:
        journal.add_task("   ", "Nom vide interdit", today)
    except EmptyNameError as error:
        print(f"[OK] EmptyNameError : {error}")
    try:
        journal.migrate_task(groceries.id, tomorrow)
    except InvalidStateTransitionError as error:
        print(f"[OK] InvalidStateTransitionError : {error}")

    # 4. Recherche, sauvegarde, rechargement et export.
    done = search(journal, status=TaskStatus.DONE)
    print(f"\nTâches terminées : {[entry.name for entry in done]}")
    save_journal(journal, "data/demo.json")
    reloaded = load_journal("data/demo.json")
    export_markdown(month_to_markdown(reloaded, 2026, 11),
                    "data/novembre-2026.md")
    print("Journal sauvegardé dans data/demo.json, "
          "mois exporté dans data/novembre-2026.md")


if __name__ == "__main__":
    main()
