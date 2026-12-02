#!/bin/sh
# Lancement du journal en un clic (Linux, macOS).
# La première fois, l'environnement Python est créé et les dépendances
# installées ; ensuite le journal démarre directement.
cd "$(dirname "$0")" || exit 1

if [ ! -x .venv/bin/python ]; then
    if ! command -v python3 >/dev/null 2>&1; then
        echo "Python 3 est introuvable : installez-le puis relancez ce fichier."
        exit 1
    fi
    echo "Première installation, une minute environ..."
    python3 -m venv .venv || exit 1
    .venv/bin/python -m pip install --quiet --disable-pip-version-check -e ".[web]" || exit 1
fi

exec .venv/bin/python -m bujo.web.launcher
