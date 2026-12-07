"""Configuration de la documentation Sphinx.

Génération, depuis la racine du dépôt :

    sphinx-build -b html docs docs/_build/html
"""

import sys
from pathlib import Path

# Rend le package importable sans installation, pour autodoc.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bujo  # noqa: E402

project = "Bullet Journal Python"
release = bujo.__version__
version = bujo.__version__
language = "fr"

extensions = [
    "myst_parser",
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
]

# Les docstrings suivent le style Google (Args, Returns, Raises).
napoleon_google_docstring = True
napoleon_numpy_docstring = False
# Les sections « Attributes » deviennent des champs de la classe, ce qui
# évite de documenter deux fois les attributs déjà trouvés par autodoc.
napoleon_use_ivar = True

autodoc_default_options = {
    "members": True,
    "undoc-members": False,
    "show-inheritance": True,
    "member-order": "bysource",
}
autodoc_typehints = "description"

html_theme = "furo"
html_title = "Bullet Journal Python"
exclude_patterns = ["_build"]

# Les pages sont écrites en Markdown (lu par myst-parser).
source_suffix = {".md": "markdown"}
# Les liens entre pages Markdown (« [Installation](installation.md) »)
# deviennent des liens entre pages HTML.
myst_heading_anchors = 3
