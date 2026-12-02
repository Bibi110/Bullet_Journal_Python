"""Saisie rapide d'une entrée avec la syntaxe du rapid logging.

Sur papier, on écrit une entrée d'un trait : le signifiant, le symbole,
puis le texte. Ce module reconnaît la même écriture dans une seule ligne
de texte, ce qui évite de remplir plusieurs champs :

=========================  ======================================
Saisie                     Résultat
=========================  ======================================
``Réviser``                tâche « Réviser »
``- Idée de projet``       note « Idée de projet »
``o Réunion``              événement « Réunion », sans heure
``o 14:30 Réunion``        événement « Réunion » à 14 h 30
``* Rendre le TP``         tâche prioritaire
``! - Utiliser un dict``   note marquée comme idée
=========================  ======================================

Chaque préfixe doit être suivi d'une espace, pour qu'un texte comme
« -5 °C » ou « *important* » ne soit pas mal interprété.
"""

import re
from dataclasses import dataclass
from datetime import time

from bujo.models.enums import Signifier

# Préfixes reconnus pour le type d'entrée. Les symboles exacts (•, ○, –)
# sont acceptés, ainsi que leurs équivalents faciles à taper au clavier.
KIND_PREFIXES: dict[str, str] = {
    "•": "task",
    ".": "task",
    "-": "note",
    "–": "note",
    "o": "event",
    "O": "event",
    "○": "event",
}

SIGNIFIER_PREFIXES: dict[str, Signifier] = {
    "*": Signifier.PRIORITY,
    "!": Signifier.INSPIRATION,
}

# Heure en tête du texte d'un événement : « 14:30 », « 9h05 », « 14h30 ».
TIME_PATTERN = re.compile(r"(\d{1,2})[:hH](\d{2})(?:\s+|$)")


@dataclass(frozen=True)
class QuickEntry:
    """Résultat de l'analyse d'une saisie rapide.

    Attributes:
        kind: ``"task"``, ``"event"``, ``"note"``, ou ``None`` si la
            saisie n'indique pas de type.
        signifier: signifiant indiqué, ou ``None``.
        event_time: heure indiquée pour un événement, ou ``None``.
        name: texte restant, sans les préfixes.
    """

    kind: str | None
    signifier: Signifier | None
    event_time: time | None
    name: str


def _take_prefix(text: str, prefixes: dict) -> tuple[object, str]:
    """Retire un préfixe d'un caractère suivi d'une espace.

    Args:
        text: texte à analyser, sans espace au début.
        prefixes: préfixes reconnus et valeur associée à chacun.

    Returns:
        La valeur du préfixe trouvé et le texte restant, ou ``None`` et le
        texte inchangé si le texte ne commence pas par un préfixe.
    """
    if len(text) > 1 and text[0] in prefixes and text[1] == " ":
        return prefixes[text[0]], text[2:].lstrip()
    return None, text


def parse_quick_entry(text: str) -> QuickEntry:
    """Analyse une saisie rapide.

    Les préfixes se lisent dans l'ordre du carnet : d'abord le
    signifiant, puis le symbole du type, puis, pour un événement, l'heure.

    Args:
        text: ligne saisie par l'utilisateur.

    Returns:
        Le type, le signifiant, l'heure et le nom reconnus. Le nom peut
        être vide si la saisie ne contenait que des préfixes ; c'est la
        création de l'entrée qui refusera alors le nom vide.

    Example:
        >>> parse_quick_entry("* o 14:30 Réunion")
        QuickEntry(kind='event', signifier=<Signifier.PRIORITY: '*'>,
                   event_time=datetime.time(14, 30), name='Réunion')
    """
    rest = text.strip()
    signifier, rest = _take_prefix(rest, SIGNIFIER_PREFIXES)
    kind, rest = _take_prefix(rest, KIND_PREFIXES)

    event_time = None
    if kind == "event":
        match = TIME_PATTERN.match(rest)
        if match:
            hour, minute = int(match.group(1)), int(match.group(2))
            # Une heure impossible (25:00) reste dans le nom plutôt que
            # de provoquer une erreur : l'utilisateur la verra et
            # corrigera.
            if hour < 24 and minute < 60:
                event_time = time(hour, minute)
                rest = rest[match.end():]

    return QuickEntry(kind, signifier, event_time, rest)
