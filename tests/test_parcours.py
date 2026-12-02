"""Parcours complets dans l'interface web et vérification de tous les liens."""

import re
from datetime import date, timedelta
from urllib.parse import urlsplit

import pytest

from bujo import TaskStatus, load_journal
from bujo.web import create_app

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
YESTERDAY = TODAY - timedelta(days=1)
DAY_URL = f"/day/{TODAY.isoformat()}"
MONTH_KEY = TODAY.strftime("%Y-%m")
NEXT_YEAR = TODAY.year + 1


@pytest.fixture
def data_path(tmp_path):
    """Retourne le chemin du fichier de données du test."""
    return tmp_path / "journal.json"


@pytest.fixture
def client(data_path):
    """Retourne un client de test branché sur un journal vide."""
    app = create_app(data_path=data_path)
    app.config["TESTING"] = True
    return app.test_client()


def post(client, url, **data):
    """Envoie un formulaire, suit la redirection et vérifie le succès."""
    data.setdefault("next", DAY_URL)
    response = client.post(url, data=data, follow_redirects=True)
    assert response.status_code == 200, url
    assert "flash-error" not in response.text, url
    return response


def add(client, where="day", key=TODAY.isoformat(), **fields):
    """Ajoute une entrée et vérifie qu'aucune erreur n'est affichée."""
    data = {"key": key, "type": "task", "name": "Tâche"}
    data.update(fields)
    return post(client, f"/add/{where}", **data)


def seed(data_path, day, name):
    """Écrit une tâche à une date passée, comme un journal tenu ce jour-là.

    L'interface refuse d'ajouter dans le passé : les tests préparent donc
    ces données directement avec la bibliothèque.
    """
    from bujo import BulletJournal, save_journal

    journal = (load_journal(data_path) if data_path.exists()
               else BulletJournal())
    task = journal.add_task(name, "", day)
    save_journal(journal, data_path)
    return task


def find(data_path, name):
    """Retourne l'entrée du journal qui porte ce nom."""
    found = load_journal(data_path).find_by_name(name)
    assert found, name
    return found[0]


def test_full_journey(client, data_path):
    """Une semaine d'utilisation, du premier ajout à l'export."""
    # Hier : une tâche oubliée.
    seed(data_path, YESTERDAY, "Oubliée hier")

    # Aujourd'hui : les trois types, saisis avec les boutons puis en
    # saisie rapide.
    add(client, name="Rendre le TP", signifier="PRIORITY",
        description="Dépôt GitHub")
    add(client, type="event", name="Réunion", time="14:30")
    add(client, type="note", name="Idée d'architecture",
        signifier="INSPIRATION")
    add(client, name="o 9:15 Cours de Python")
    add(client, name="- Penser au café")
    add(client, name="* Payer la cantine")

    journal = load_journal(data_path)
    log = journal.get_daily_log(TODAY)
    assert [e.KIND for e in log.entries] == [
        "task", "event", "note", "event", "note", "task",
    ]
    assert log.entries[3].event_time.strftime("%H:%M") == "09:15"
    assert log.entries[5].signifier.name == "PRIORITY"

    # La page du jour propose de trier la tâche d'hier, puis la rattrape.
    page = client.get(DAY_URL).text
    assert "1 tâche restée ouverte" in page
    post(client, f"{DAY_URL}/catch-up")
    assert "restée ouverte" not in client.get(DAY_URL).text

    # Cycle de vie : terminer, rouvrir, abandonner, reporter, planifier.
    tp = find(data_path, "Rendre le TP")
    post(client, f"/entry/{tp.id}/complete")
    post(client, f"/entry/{tp.id}/reopen")
    cantine = find(data_path, "Payer la cantine")
    post(client, f"/entry/{cantine.id}/cancel")
    post(client, f"/entry/{tp.id}/migrate", target=TOMORROW.isoformat())
    copy = load_journal(data_path).get_todo_tasks(TOMORROW)[0]
    post(client, f"/entry/{copy.id}/schedule", target=f"{NEXT_YEAR}-02")

    journal = load_journal(data_path)
    assert journal.find_entry(tp.id).status == TaskStatus.MIGRATED
    assert journal.find_entry(cantine.id).status == TaskStatus.CANCELLED
    assert journal.find_entry(copy.id).status == TaskStatus.SCHEDULED
    assert len(journal.future_log) == 1

    # Mois, Future Log, collections.
    add(client, where="month", key=MONTH_KEY, name="Loyer")
    add(client, where="future", key=f"{NEXT_YEAR}-03", name="Vacances")
    post(client, f"/month/{NEXT_YEAR}-02/pull")
    post(client, "/collections/create", name="Lecture")
    add(client, where="collection", key="Lecture", type="note", name="Dune")

    # Recherche et exports.
    assert "Dune" in client.get("/search?q=dune").text
    assert client.get(f"/export/day/{TODAY.isoformat()}.md").status_code == 200
    assert client.get(f"/export/month/{MONTH_KEY}.md").status_code == 200

    # Fin de mois : tout ce qui reste passe au mois suivant.
    post(client, f"/month/{MONTH_KEY}/migrate")
    journal = load_journal(data_path)
    assert journal.get_todo_tasks(TODAY) == []

    # Suppressions.
    note = find(data_path, "Penser au café")
    post(client, f"/entry/{note.id}/delete")
    post(client, "/collections/Lecture/delete")
    journal = load_journal(data_path)
    assert journal.find_by_name("Penser au café") == []
    assert journal.collections == []


GET_LINK = re.compile(r'href="(/[^"#]*)"')


def test_every_link_of_every_page_works(client, data_path):
    """Un robot suit tous les liens internes : aucun ne doit échouer."""
    seed(data_path, YESTERDAY, "Hier")
    add(client, name="Aujourd'hui")
    add(client, type="event", name="Réunion", time="10:00")
    add(client, where="month", key=MONTH_KEY, name="Du mois")
    add(client, where="future", key=f"{NEXT_YEAR}-01", name="Plus tard")
    post(client, "/collections/create", name="Lecture")
    add(client, where="collection", key="Lecture", type="note", name="Dune")

    to_visit = [DAY_URL, "/search?q=e"]
    seen = set()
    while to_visit:
        url = to_visit.pop()
        if url in seen:
            continue
        seen.add(url)
        # « / » redirige vers la page du jour : on suit la redirection.
        response = client.get(url, follow_redirects=True)
        assert response.status_code == 200, url
        if response.mimetype != "text/html":
            continue
        for link in GET_LINK.findall(response.text):
            link = link.replace("&amp;", "&")
            path = urlsplit(link).path
            # Le robot reste sur quelques semaines autour d'aujourd'hui,
            # sinon les flèches « jour suivant » le feraient tourner sans
            # fin.
            if re.fullmatch(r"/day/\d{4}-\d{2}-\d{2}", path):
                day = date.fromisoformat(path.rsplit("/", 1)[1])
                if abs((day - TODAY).days) > 45:
                    continue
            if path == "/future" and "month=" in link:
                key = link.split("month=")[1][:7]
                year, month = map(int, key.split("-"))
                if abs((year - TODAY.year) * 12 + month - TODAY.month) > 3:
                    continue
            if re.fullmatch(r"/month/\d{4}-\d{2}", path):
                year, month = map(int, path.rsplit("/", 1)[1].split("-"))
                if abs((year - TODAY.year) * 12 + month - TODAY.month) > 2:
                    continue
            if link not in seen:
                to_visit.append(link)
    # Toutes les pages ont bien été parcourues.
    for page in ("/future", "/collections", "/collections/Lecture",
                 "/index", "/phone", f"/month/{MONTH_KEY}"):
        assert page in seen, page
    assert any(url.startswith("/static/") for url in seen)
    assert any(url.startswith("/export/") for url in seen)


@pytest.mark.parametrize(
    "url",
    [DAY_URL, f"/month/{MONTH_KEY}", "/future", "/collections",
     "/collections/Lecture", "/index", "/search?q=a", "/phone"],
)
def test_every_page_is_well_formed(client, url):
    """Chaque page a un titre, une navigation et un seul h1."""
    post(client, "/collections/create", name="Lecture")
    page = client.get(url).text
    assert page.count("<h1") == 1
    assert "<title>" in page and "| BuJo</title>" in page
    assert 'aria-label="Pages du journal"' in page
    assert 'id="contenu"' in page
    # Un bouton sans texte visible (icône seule) doit porter un nom lisible
    # par les lecteurs d'écran.
    for attrs, inner in re.findall(r"<button([^>]*)>(.*?)</button>", page,
                                   flags=re.S):
        text = re.sub(r"<svg.*?</svg>|<[^>]+>", "", inner, flags=re.S)
        if not text.strip():
            assert "aria-label" in attrs, attrs
