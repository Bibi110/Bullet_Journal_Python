"""Configuration de la journalisation (module ``logging``).

La bibliothèque se contente d'émettre des messages. C'est l'application
qui l'utilise (script, interface web) qui décide où ils sont écrits, en
appelant :func:`setup_logging` une fois au démarrage.
"""

import logging
from pathlib import Path

LOGGER_NAME: str = "bujo"
DEBUG_FILE: str = "debug.log"
ERROR_FILE: str = "errors.log"
LOG_FORMAT: str = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def setup_logging(log_dir: str | Path = "logs") -> logging.Logger:
    """Configure l'écriture des logs de la bibliothèque dans deux fichiers.

    * ``debug.log`` reçoit tous les messages, à partir du niveau DEBUG ;
    * ``errors.log`` ne reçoit que les niveaux ERROR et CRITICAL.

    Appeler la fonction plusieurs fois ne duplique pas les messages : les
    anciens gestionnaires sont retirés avant d'installer les nouveaux.

    Args:
        log_dir: dossier des fichiers de log. Il est créé s'il n'existe
            pas.

    Returns:
        Le logger ``"bujo"``, parent de tous les loggers de la
        bibliothèque.
    """
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.DEBUG)
    # Les messages restent dans les deux fichiers : sans cela, ils
    # remonteraient aussi vers la console si l'application (ou le serveur
    # web) y affiche ses propres logs.
    logger.propagate = False
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(LOG_FORMAT)

    debug_handler = logging.FileHandler(
        log_dir / DEBUG_FILE, encoding="utf-8"
    )
    debug_handler.setLevel(logging.DEBUG)
    debug_handler.setFormatter(formatter)
    logger.addHandler(debug_handler)

    error_handler = logging.FileHandler(
        log_dir / ERROR_FILE, encoding="utf-8"
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)
    logger.addHandler(error_handler)

    return logger
