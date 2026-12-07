"""Index : la table des matières du journal."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IndexLine:
    """Ligne de l'index : un log ou une collection du journal.

    Attributes:
        kind: nature de la page : ``"daily"``, ``"monthly"``,
            ``"future"`` ou ``"collection"``.
        title: titre de la page.
        key: clé qui permet de retrouver la page : ``"2026-11-24"`` pour
            un jour, ``"2026-11"`` pour un mois, ``"future"`` pour le
            Future Log, le nom pour une collection.
        entry_count: nombre d'entrées de la page.
    """

    kind: str
    title: str
    key: str
    entry_count: int
