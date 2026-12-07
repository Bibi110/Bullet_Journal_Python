"""Exceptions personnalisées de la bibliothèque.

Toutes les exceptions héritent de :class:`BujoError`. L'appelant peut donc
attraper n'importe quelle erreur de la bibliothèque avec un seul
``except BujoError``, ou cibler une erreur précise.
"""


class BujoError(Exception):
    """Classe de base de toutes les erreurs de la bibliothèque."""


class EmptyNameError(BujoError):
    """Le nom d'une entrée ou d'une collection est vide."""


class InvalidDateError(BujoError):
    """Une date est invalide ou incohérente avec le log visé."""


class InvalidStateTransitionError(BujoError):
    """Un changement d'état est interdit.

    Exemples : terminer une tâche abandonnée, migrer une note.
    """


class EntryNotFoundError(BujoError):
    """Aucune entrée ne correspond à l'identifiant demandé."""


class LogNotFoundError(BujoError):
    """Le log ou la collection demandé n'existe pas."""


class StorageError(BujoError):
    """La sauvegarde ou le chargement du journal a échoué."""
