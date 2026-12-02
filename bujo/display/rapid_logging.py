"""Affichage texte d'un log avec les symboles du rapid logging."""

from bujo.journal.log import Log

LEGEND: str = (
    "• à faire   × terminée   > migrée   < planifiée   "
    "~~abandonnée~~   ○ événement   – note   * priorité   ! idée"
)


def render_log(log: Log) -> str:
    """Retourne un log sous forme de texte.

    Chaque entrée occupe une ligne, précédée de son symbole et, le cas
    échéant, de son signifiant.

    Args:
        log: log à afficher.

    Returns:
        Le titre du log, une ligne de soulignement, puis une ligne par
        entrée. Un log vide affiche ``"(aucune entrée)"``.

    Example:
        >>> print(render_log(journal.get_daily_log(date(2026, 11, 24))))
        Journal du 24/11/2026
        =====================
        * • Finir l'exercice 4
        ○ 14:30 Réunion projet
        ! – Idée d'architecture
    """
    lines = [log.title, "=" * len(log.title)]
    if len(log) == 0:
        lines.append("(aucune entrée)")
    for entry in log.entries:
        lines.append(str(entry))
    return "\n".join(lines)
