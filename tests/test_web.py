"""Tests de l'interface web."""

from datetime import date, timedelta

import pytest

from bujo import TaskStatus, load_journal
from bujo.web import create_app

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
DAY_URL = f"/day/{TODAY.isoformat()}"
MONTH_KEY = TODAY.strftime("%Y-%m")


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


def add(client, where="day", key=TODAY.isoformat(), **fields):
    """Envoie le formulaire d'ajout d'une entrée."""
    data = {"key": key, "type": "task", "name": "Courses", "next": DAY_URL}
    data.update(fields)
    return client.post(f"/add/{where}", data=data, follow_redirects=True)


def post(client, url, **data):
    """Envoie un formulaire et suit la redirection."""
    data.setdefault("next", DAY_URL)
    return client.post(url, data=data, follow_redirects=True)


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


def only_task(data_path):
    """Retourne la seule tâche du journal du jour."""
    return load_journal(data_path).get_daily_log(TODAY).get_tasks()[0]


def test_home_redirects_to_today(client):
    """L'accueil renvoie vers la page du jour."""
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith(DAY_URL)


def test_empty_day_invites_to_write(client):
    """Un jour vide propose d'écrire la première entrée."""
    response = client.get(DAY_URL)
    assert response.status_code == 200
    assert "Page blanche" in response.text


def test_add_task_is_saved_and_shown(client, data_path):
    """Une tâche ajoutée est sauvegardée et affichée."""
    response = add(client, description="Pain", signifier="PRIORITY")
    assert "Entrée ajoutée." in response.text
    assert "Courses" in response.text
    task = only_task(data_path)
    assert (task.name, task.description) == ("Courses", "Pain")
    assert task.signifier.name == "PRIORITY"


def test_add_event_and_note(client, data_path):
    """Les événements et les notes s'ajoutent aussi."""
    add(client, type="event", name="Réunion", time="14:30")
    add(client, type="event", name="Fête", signifier="INCONNU")
    add(client, type="note", name="Idée")
    log = load_journal(data_path).get_daily_log(TODAY)
    assert [event.name for event in log.get_events()] == ["Réunion", "Fête"]
    assert log.get_events()[0].event_time.hour == 14
    assert [note.name for note in log.get_notes()] == ["Idée"]
    assert "14:30" in client.get(DAY_URL).text


@pytest.mark.parametrize(
    "fields",
    [{"name": "  "}, {"type": "event", "time": "99:99"}, {"key": "hier"}],
)
def test_invalid_form_shows_an_error(client, data_path, fields):
    """Une saisie invalide affiche un message et n'enregistre rien."""
    response = add(client, **fields)
    assert "flash-error" in response.text
    assert not data_path.exists()


def test_task_lifecycle(client, data_path):
    """Terminer, rouvrir, abandonner puis supprimer une tâche."""
    add(client)
    task_id = only_task(data_path).id
    for action, status in [
        ("complete", TaskStatus.DONE),
        ("reopen", TaskStatus.TODO),
        ("cancel", TaskStatus.CANCELLED),
    ]:
        response = post(client, f"/entry/{task_id}/{action}")
        assert response.status_code == 200
        assert only_task(data_path).status == status
    post(client, f"/entry/{task_id}/delete")
    assert len(load_journal(data_path).get_daily_log(TODAY)) == 0


def test_forbidden_transition_shows_an_error(client, data_path):
    """Une transition interdite affiche un message d'erreur."""
    add(client)
    task_id = only_task(data_path).id
    post(client, f"/entry/{task_id}/cancel")
    response = post(client, f"/entry/{task_id}/complete")
    assert "Transition interdite" in response.text


def test_migrate_one_task(client, data_path):
    """Migrer une tâche crée une copie le jour visé."""
    add(client)
    task_id = only_task(data_path).id
    response = post(
        client, f"/entry/{task_id}/migrate", target=TOMORROW.isoformat()
    )
    assert "Tâche migrée" in response.text
    journal = load_journal(data_path)
    assert journal.find_entry(task_id).status == TaskStatus.MIGRATED
    assert len(journal.get_todo_tasks(TOMORROW)) == 1


def test_migrate_to_the_same_day_shows_an_error(client, data_path):
    """Migrer vers le jour même est refusé."""
    add(client)
    task_id = only_task(data_path).id
    response = post(
        client, f"/entry/{task_id}/migrate", target=TODAY.isoformat()
    )
    assert "flash-error" in response.text
    assert only_task(data_path).status == TaskStatus.TODO


def test_migrate_whole_day(client, data_path):
    """Toutes les tâches en cours du jour sont migrées d'un coup."""
    add(client, name="A")
    add(client, name="B")
    response = post(client, f"{DAY_URL}/migrate", target=TOMORROW.isoformat())
    assert "2 tâche(s) migrée(s)" in response.text
    assert len(load_journal(data_path).get_todo_tasks(TOMORROW)) == 2


def test_schedule_then_pull_into_month(client, data_path):
    """Une tâche planifiée passe par le Future Log puis rejoint son mois."""
    add(client)
    task_id = only_task(data_path).id
    year = TODAY.year + 1
    key = f"{year}-03"
    response = post(
        client, f"/entry/{task_id}/schedule", target=key, next="/future"
    )
    assert f"Mars {year}" in response.text
    # Un mois à venir se consulte dans le Future Log.
    future_page = client.get(f"/month/{key}", follow_redirects=True).text
    assert "Future Log" in future_page and "Courses" in future_page

    response = post(client, f"/month/{key}/pull", next=f"/month/{key}")
    assert "1 entrée(s) ajoutée(s) au mois." in response.text
    journal = load_journal(data_path)
    assert len(journal.future_log) == 0
    assert len(journal.get_monthly_log(year, 3)) == 1


def test_month_page_and_month_migration(client):
    """La page du mois affiche le calendrier et migre vers le mois suivant."""
    add(client)
    add(client, where="month", key=MONTH_KEY, name="Impôts")
    page = client.get(f"/month/{MONTH_KEY}")
    assert page.status_code == 200
    assert "Impôts" in page.text
    assert "calendar" in page.text

    response = post(
        client, f"/month/{MONTH_KEY}/migrate", next=f"/month/{MONTH_KEY}"
    )
    assert "2 tâche(s) migrée(s)" in response.text


def test_future_page(client, tmp_path):
    """Une entrée ajoutée au Future Log apparaît sous son mois."""
    empty = create_app(data_path=tmp_path / "vide.json").test_client()
    assert "Rien de prévu pour les mois" in empty.get("/future").text
    year = TODAY.year + 1
    add(client, where="future", key=f"{year}-06", name="Vacances")
    page = client.get("/future").text
    assert "Vacances" in page
    assert f"Juin {year}" in page


def test_collections(client, data_path):
    """Créer, remplir puis supprimer une collection."""
    assert "Aucune collection" in client.get("/collections").text
    response = post(client, "/collections/create", name="Lecture")
    assert "Cette collection est vide" in response.text
    add(client, where="collection", key="Lecture", type="note", name="Dune")
    assert "Dune" in client.get("/collections/Lecture").text
    assert "Lecture" in client.get("/collections").text

    response = post(client, "/collections/Lecture/delete")
    assert "supprimée" in response.text
    assert load_journal(data_path).collections == []


def test_unknown_collection_is_a_404(client):
    """Une collection inexistante affiche la page d'erreur."""
    response = client.get("/collections/Absente")
    assert response.status_code == 404
    assert "Page introuvable" in response.text


@pytest.mark.parametrize(
    "url", ["/day/hier", "/month/2026-13", "/month/x", "/export/day/hier.md"]
)
def test_invalid_address_is_a_404(client, url):
    """Une date invalide dans l'adresse affiche la page d'erreur."""
    assert client.get(url).status_code == 404


def test_index_lists_pages(client):
    """L'index cite les pages du journal avec un lien."""
    add(client)
    post(client, "/collections/create", name="Lecture")
    add(client, where="month", key=MONTH_KEY, name="Impôts")
    page = client.get("/index").text
    assert "Future Log" in page
    assert DAY_URL in page
    assert "/collections/Lecture" in page
    assert f"/month/{MONTH_KEY}" in page


def test_search(client):
    """La recherche combine les critères du formulaire."""
    add(client, name="Acheter du pain", signifier="PRIORITY")
    add(client, type="note", name="Idée de pain perdu")
    post(client, "/collections/create", name="Lecture")
    add(client, where="collection", key="Lecture", type="note",
        name="Painless")
    add(client, where="month", key=MONTH_KEY, name="Pain du mois")
    add(client, where="future", key=f"{TODAY.year + 1}-01",
        name="Pain futur")

    assert "Combine les critères" in client.get("/search").text
    assert "5 résultat(s)" in client.get("/search?q=pain").text
    page = client.get(
        "/search?q=pain&type=task&status=TODO&signifier=PRIORITY"
        f"&start={TODAY.isoformat()}&end={TODAY.isoformat()}"
    ).text
    assert "1 résultat(s)" in page
    assert "Acheter du pain" in page
    assert "Aucune entrée ne correspond" in client.get("/search?q=zzz").text


def test_markdown_exports(client):
    """Le jour et le mois se téléchargent en Markdown."""
    add(client)
    day = client.get(f"/export/day/{TODAY.isoformat()}.md")
    assert day.mimetype == "text/markdown"
    assert "attachment" in day.headers["Content-Disposition"]
    assert "- • Courses" in day.text
    month = client.get(f"/export/month/{MONTH_KEY}.md")
    assert "- • Courses" in month.text


@pytest.mark.parametrize(
    "target", ["//exemple.org", "https://exemple.org", "/\\exemple.org"]
)
def test_redirect_stays_on_the_site(client, target):
    """Le champ « next » ne peut pas renvoyer vers un autre site."""
    response = client.post(
        "/add/day",
        data={"key": TODAY.isoformat(), "name": "A", "next": target},
    )
    assert response.headers["Location"] == "/"


def test_corrupted_data_file_is_reported(client, data_path):
    """Un fichier de données illisible est signalé, pas écrasé."""
    data_path.write_text("pas du JSON", encoding="utf-8")
    response = client.get(DAY_URL)
    assert response.status_code == 404
    assert "Chargement impossible" in response.text
    add(client)
    assert data_path.read_text(encoding="utf-8") == "pas du JSON"


def test_log_dir_option_creates_log_files(tmp_path):
    """L'option log_dir active l'écriture des fichiers de log."""
    create_app(data_path=tmp_path / "j.json", log_dir=tmp_path / "logs")
    assert (tmp_path / "logs" / "debug.log").exists()


def test_form_from_another_site_is_refused(client, data_path):
    """Un formulaire envoyé depuis un autre site est refusé."""
    response = client.post(
        "/add/day",
        data={"key": TODAY.isoformat(), "name": "Piège"},
        headers={"Origin": "https://site-piege.example"},
    )
    assert response.status_code == 403
    assert not data_path.exists()


def test_form_from_the_same_site_is_accepted(client, data_path):
    """Un formulaire envoyé par le journal lui-même est accepté."""
    response = client.post(
        "/add/day",
        data={"key": TODAY.isoformat(), "name": "Courses"},
        headers={"Origin": "http://localhost"},
    )
    assert response.status_code == 302
    assert data_path.exists()


def test_home_screen_files_are_served(client):
    """Le manifeste et les icônes de l'écran d'accueil sont servis."""
    page = client.get(DAY_URL).text
    assert "manifest.webmanifest" in page
    assert "apple-touch-icon.png" in page
    manifest = client.get("/static/manifest.webmanifest")
    assert manifest.mimetype == "application/manifest+json"
    assert manifest.get_json()["short_name"] == "BuJo"
    for name in ["icon.svg", "icon-192.png", "icon-512.png",
                 "apple-touch-icon.png"]:
        assert client.get(f"/static/{name}").status_code == 200


@pytest.mark.parametrize(
    ("text", "kind", "name"),
    [
        ("- Idée rapide", "note", "Idée rapide"),
        ("o 9:15 Cours", "event", "Cours"),
        ("* Urgent", "task", "Urgent"),
    ],
)
def test_quick_entry_from_the_form(client, data_path, text, kind, name):
    """La saisie rapide l'emporte sur les boutons du formulaire."""
    add(client, name=text, type="task", signifier="NONE")
    entry = load_journal(data_path).get_daily_log(TODAY).entries[0]
    assert entry.KIND == kind
    assert entry.name == name
    if kind == "event":
        assert entry.event_time.strftime("%H:%M") == "09:15"
    if name == "Urgent":
        assert entry.signifier.name == "PRIORITY"


def test_day_shows_progress(client, data_path):
    """La page du jour affiche l'avancement des tâches."""
    add(client, name="A")
    add(client, name="B")
    post(client, f"/entry/{only_task(data_path).id}/complete")
    page = client.get(DAY_URL).text
    assert "<strong>1</strong> sur 2 tâches faites" in page
    assert page.count("progress-seg is-done") == 1


def test_open_tasks_of_previous_days_are_reviewed(client, data_path):
    """Les tâches restées ouvertes la veille sont proposées au tri."""
    yesterday = (TODAY - timedelta(days=1)).isoformat()
    seed(data_path, TODAY - timedelta(days=1), "Restée ouverte")
    page = client.get(DAY_URL).text
    assert "1 tâche restée ouverte" in page
    assert "Reporter ici" in page
    # Un jour passé ne propose pas de rattrapage.
    assert "restée ouverte" not in client.get(f"/day/{yesterday}").text


def test_catch_up_moves_open_tasks_to_the_day(client, data_path):
    """« Tout reporter » ramène les tâches ouvertes au jour affiché."""
    for offset in (1, 2):
        seed(data_path, TODAY - timedelta(days=offset), f"Vieille {offset}")
    response = post(client, f"{DAY_URL}/catch-up")
    assert "2 tâche(s) reportée(s)" in response.text
    journal = load_journal(data_path)
    assert len(journal.get_todo_tasks(TODAY)) == 2
    assert journal.get_pending_tasks(TODAY) == []


def test_month_calendar_marks_entries(client):
    """Le calendrier marque chaque entrée d'un jour."""
    add(client, name="A")
    add(client, type="note", name="B")
    page = client.get(f"/month/{MONTH_KEY}").text
    assert "mark mark-todo" in page
    assert "mark mark-note" in page


def test_phone_page_shows_address_and_qr(client):
    """La page téléphone donne l'adresse réseau et son QR code."""
    page = client.get("/phone").text
    assert "<svg" in page
    assert 'stroke="currentColor"' in page
    assert ":80/" in page or "http://" in page
    # Le serveur de test n'écoute que la machine : un avertissement
    # l'explique.
    assert "ouvert qu'à cet ordinateur" in page


def test_phone_page_without_warning_when_listening(tmp_path, monkeypatch):
    """Sans avertissement quand le serveur écoute le réseau."""
    monkeypatch.setenv("BUJO_HOST", "0.0.0.0")
    app = create_app(data_path=tmp_path / "j.json")
    page = app.test_client().get("/phone", base_url="http://pc:8000").text
    assert ":8000/" in page
    assert "ouvert qu'à cet ordinateur" not in page


def test_day_side_column(client):
    """La colonne de droite montre le mois, ce qui arrive et la semaine."""
    soon = (TODAY + timedelta(days=3)).isoformat()
    add(client, key=soon, type="event", name="Partiel", time="09:00")
    add(client, key=soon, name="Réviser", signifier="PRIORITY")
    done_day = TODAY.isoformat()
    add(client, key=done_day, name="Fini")
    page = client.get(DAY_URL).text
    assert 'class="week"' not in page
    assert 'class="mini"' not in page
    assert "Partiel" in page and "Réviser" in page
    assert "Cette semaine" in page


def test_upcoming_includes_future_log(client):
    """« À venir » cite aussi le Future Log des mois suivants."""
    year = TODAY.year + 1
    add(client, where="future", key=f"{year}-01", name="Inscription stage")
    page = client.get(DAY_URL).text
    assert "Inscription stage" in page
    assert "Janvier" in page


def test_upcoming_is_empty_without_plans(client):
    """Sans rien de prévu, « À venir » le dit."""
    assert "Rien de prévu" in client.get(DAY_URL).text


def test_week_summary_counts(client, data_path):
    """Le bilan de la semaine compte faites, reportées et abandonnées."""
    from bujo.web.app import week_summary

    for name in ("A", "B", "C", "D"):
        add(client, name=name)
    journal = load_journal(data_path)
    tasks = journal.get_daily_log(TODAY).get_tasks()
    journal.complete_task(tasks[0].id)
    journal.migrate_task(tasks[1].id, TOMORROW)
    journal.cancel_task(tasks[2].id)
    monday = TODAY - timedelta(days=TODAY.weekday())
    summary = week_summary(journal, monday)
    assert summary == {"done": 1, "moved": 1, "cancelled": 1}


def test_main_composer_is_docked(client):
    """La ligne d'ajout du jour est ancrée en bas sur téléphone."""
    page = client.get(DAY_URL).text
    assert "composer composer-dock" in page
    assert "data-detect" in page


def test_upcoming_and_summary_ignore_out_of_range(client, data_path):
    """Le mois en cours et les jours hors de la semaine sont écartés."""
    from bujo.web.app import week_summary

    add(client, where="future", key=MONTH_KEY, name="Déjà ce mois-ci")
    seed(data_path, TODAY - timedelta(days=10), "Ancienne")
    journal = load_journal(data_path)
    journal.complete_task(journal.get_daily_log(
        TODAY - timedelta(days=10)).get_tasks()[0].id)
    monday = TODAY - timedelta(days=TODAY.weekday())
    assert week_summary(journal, monday)["done"] == 0
    page = client.get(DAY_URL).text
    upcoming = page[page.index("side-next"):page.index("side-week")]
    assert "Déjà ce mois-ci" not in upcoming


def test_edit_entry_from_the_interface(client, data_path):
    """Le formulaire « Modifier » change nom, description et signifiant."""
    add(client, name="Reviser")
    task_id = only_task(data_path).id
    response = post(client, f"/entry/{task_id}/edit", name="Réviser le TP",
                    description="Chapitre 3", signifier="PRIORITY")
    assert "Entrée modifiée." in response.text
    task = only_task(data_path)
    assert (task.name, task.description) == ("Réviser le TP", "Chapitre 3")
    assert task.signifier.name == "PRIORITY"
    assert task.id == task_id


def test_edit_event_time_from_the_interface(client, data_path):
    """L'heure d'un événement se modifie et se retire."""
    add(client, type="event", name="Réunion", time="14:30")
    event = load_journal(data_path).get_daily_log(TODAY).get_events()[0]
    post(client, f"/entry/{event.id}/edit", name="Réunion", time="16:00",
         signifier="NONE")
    event = load_journal(data_path).find_entry(event.id)
    assert event.event_time.strftime("%H:%M") == "16:00"
    post(client, f"/entry/{event.id}/edit", name="Réunion", time="",
         signifier="NONE")
    assert load_journal(data_path).find_entry(event.id).event_time is None
    response = post(client, f"/entry/{event.id}/edit", name="Réunion",
                    time="99:99")
    assert "flash-error" in response.text


def test_edit_with_empty_name_shows_an_error(client, data_path):
    """Un nom vide est refusé à la modification."""
    add(client)
    task_id = only_task(data_path).id
    response = post(client, f"/entry/{task_id}/edit", name=" ")
    assert "flash-error" in response.text
    assert only_task(data_path).name == "Courses"


def test_destination_is_shown(client, data_path):
    """Une tâche reportée indique où elle est partie."""
    add(client, name="Vers demain")
    add(client, name="Vers le futur")
    tasks = load_journal(data_path).get_daily_log(TODAY).get_tasks()
    post(client, f"/entry/{tasks[0].id}/migrate", target=TOMORROW.isoformat())
    post(client, f"/entry/{tasks[1].id}/schedule",
         target=f"{TODAY.year + 1}-03")
    page = client.get(DAY_URL).text
    assert f"→ {TOMORROW:%d/%m}" in page
    assert f"→ mars {TODAY.year + 1}" in page


def test_destination_label_without_destination():
    """Sans destination connue, rien n'est affiché."""
    from bujo import Task
    from bujo.web.app import destination_label

    assert destination_label(Task("Ancienne")) == ""


def test_delete_asks_for_confirmation(client):
    """Le bouton Supprimer demande une confirmation."""
    add(client)
    assert "data-confirm=" in client.get(DAY_URL).text


def test_search_presets_and_actions(client):
    """Les recherches prêtes listent les tâches à faire, avec leurs actions."""
    add(client, name="À faire")
    page = client.get("/search").text
    assert "Toutes les tâches à faire" in page
    results = client.get("/search?type=task&status=TODO").text
    assert "1 résultat(s)" in results
    assert "glyph-check" in results


def test_done_task_glyph_reopens_it(client, data_path):
    """Le × d'une tâche faite est un bouton qui la remet à faire."""
    add(client)
    task_id = only_task(data_path).id
    post(client, f"/entry/{task_id}/complete")
    page = client.get(DAY_URL).text
    assert "Remettre à faire « Courses »" in page
    assert "glyph-undo" in page


def test_open_task_of_yesterday_can_be_marked_done(client, data_path):
    """Le bandeau propose « Faite » pour une tâche oubliée hier."""
    seed(data_path, TODAY - timedelta(days=1), "Faite hier")
    page = client.get(DAY_URL).text
    assert "Faite</button>" in page
    task = load_journal(data_path).find_by_name("Faite hier")[0]
    response = post(client, f"/entry/{task.id}/complete")
    assert "Tâche terminée." in response.text
    assert "restée ouverte" not in response.text


def test_task_menu_starts_with_terminer(client):
    """Le menu d'une tâche à faire commence par « Terminer »."""
    add(client)
    page = client.get(DAY_URL).text
    panel = page[page.index('class="entry-panel"'):]
    assert panel.index("Terminer") < panel.index("Reporter au")
    assert "Autre date…" in panel


def test_task_on_a_future_day_appears_in_the_future_page(client):
    """Une tâche posée sur un jour d'un mois à venir apparaît dans Futur."""
    later = date(TODAY.year + 1, 1, 14)
    add(client, key=later.isoformat(), name="Prévue sur un jour")
    page = client.get("/future").text
    assert "Prévue sur un jour" in page
    assert f"Janvier {TODAY.year + 1}" in page
    assert f"day={later.isoformat()}" in page
    assert "Rien de prévu" not in page


def test_day_page_shows_only_the_day(client):
    """La page Jour n'a plus de bandeau de semaine ni de mini-calendrier."""
    page = client.get(DAY_URL).text
    assert "week-day" not in page
    assert "mini-number" not in page


def test_future_day_redirects_to_where_it_is_planned(client):
    """Un jour futur se prépare dans Mois (ce mois-ci) ou dans Futur."""
    later = date(TODAY.year + 1, 1, 14)
    response = client.get(f"/day/{later.isoformat()}")
    assert response.status_code == 302
    assert "/future?" in response.headers["Location"]
    assert f"day={later.isoformat()}" in response.headers["Location"]
    if TOMORROW.month == TODAY.month:
        response = client.get(f"/day/{TOMORROW.isoformat()}")
        assert f"/month/{MONTH_KEY}?day=" in response.headers["Location"]


def test_next_month_page_redirects_to_future(client):
    """La page Mois ne montre que le mois en cours et les mois passés."""
    year, month = (TODAY.year + 1, 1) if TODAY.month == 12 else (
        TODAY.year, TODAY.month + 1)
    response = client.get(f"/month/{year}-{month:02d}")
    assert response.status_code == 302
    assert "/future?month=" in response.headers["Location"]
    page = client.get(f"/month/{MONTH_KEY}").text
    assert "Mois suivants : Futur" in page
    assert 'aria-label="Mois précédent"' not in page


def test_month_calendar_plans_a_day_of_this_month(client, data_path):
    """Dans Mois, choisir un jour à venir y note l'entrée."""
    page = client.get(f"/month/{MONTH_KEY}").text
    assert f"/day/{TODAY.isoformat()}" in page
    if TOMORROW.month == TODAY.month:
        assert f"day={TOMORROW.isoformat()}" in page
        chosen = client.get(
            f"/month/{MONTH_KEY}?day={TOMORROW.isoformat()}").text
        assert f'value="{TOMORROW.isoformat()}"' in chosen
        assert "Noter plutôt sans jour précis" in chosen
        post(client, "/add/month", key=TOMORROW.isoformat(),
             type="event", name="Rendez-vous", time="15:00")
        journal = load_journal(data_path)
        entry = journal.find_by_name("Rendez-vous")[0]
        assert entry.log_date == TOMORROW
        assert journal.find_log_of(entry.id).title == journal.get_monthly_log(
            TODAY.year, TODAY.month).title


def test_month_entry_for_today_is_shown_on_the_day(client):
    """Ce que Mois a noté pour aujourd'hui apparaît dans Jour."""
    post(client, "/add/month", key=TODAY.isoformat(), name="Noté au mois")
    page = client.get(DAY_URL).text
    assert "Prévu pour aujourd'hui" in page
    assert "Noté au mois" in page


def test_invalid_chosen_day_is_ignored(client):
    """Un jour choisi hors du mois ou passé n'est pas retenu."""
    page = client.get(f"/month/{MONTH_KEY}?day=1999-01-01").text
    assert "sans jour précis" in page
    page = client.get(f"/month/{MONTH_KEY}?day=pas-une-date").text
    assert "sans jour précis" in page
    yesterday = TODAY - timedelta(days=1)
    if yesterday.month == TODAY.month:
        page = client.get(
            f"/month/{MONTH_KEY}?day={yesterday.isoformat()}").text
        assert "sans jour précis" in page


def test_future_calendar(client, data_path):
    """Futur : calendrier des mois suivants, un jour se choisit et se note."""
    year, month = (TODAY.year + 1, 1) if TODAY.month == 12 else (
        TODAY.year, TODAY.month + 1)
    key = f"{year}-{month:02d}"
    page = client.get("/future").text
    assert 'class="calendar"' in page
    assert f"month={key}&amp;day={key}-10" in page
    assert "Ce mois-ci : Mois" in page
    # Un mois déjà passé ou en cours ramène au mois prochain.
    for asked in (MONTH_KEY, "nimporte"):
        other = client.get(f"/future?month={asked}").text
        assert f'name="key" value="{key}"' in other

    later_key = f"{year + 1}-{month:02d}"
    later = client.get(f"/future?month={later_key}").text
    assert 'aria-label="Mois précédent"' in later

    chosen = client.get(f"/future?month={key}&day={key}-10").text
    assert f'value="{key}-10"' in chosen
    post(client, "/add/future", key=f"{key}-10", name="Partiel")
    post(client, "/add/future", key=key, name="Tout le mois")
    journal = load_journal(data_path)
    assert {e.name: e.log_date.day for e in journal.future_log.entries} == {
        "Partiel": 10, "Tout le mois": 1,
    }
    page = client.get("/future").text
    assert "Partiel" in page and "Tout le mois" in page


def test_day_field_of_the_month_composer(client, data_path):
    """Le champ « Jour » de la page Mois date l'entrée de ce jour."""
    page = client.get(f"/month/{MONTH_KEY}").text
    assert 'name="day"' in page
    assert f'min="{TODAY.isoformat()}"' in page
    post(client, "/add/month", key=MONTH_KEY, day=TODAY.isoformat(),
         name="Avec un jour")
    entry = load_journal(data_path).find_by_name("Avec un jour")[0]
    assert entry.log_date == TODAY
    response = post(client, "/add/month", key=MONTH_KEY,
                    day=f"{TODAY.year + 1}-01-10", name="Hors du mois")
    assert "flash-error" in response.text
    assert "Future Log" in response.text


def test_day_field_of_the_future_composer(client, data_path):
    """Le champ « Jour » du Future Log date l'entrée de ce jour."""
    later = f"{TODAY.year + 1}-02-10"
    page = client.get("/future").text
    assert 'name="day"' in page
    post(client, "/add/future", key=f"{TODAY.year + 1}-01", day=later,
         name="Partiel")
    entry = load_journal(data_path).find_by_name("Partiel")[0]
    assert entry.log_date.isoformat() == later
    response = post(client, "/add/future", key=f"{TODAY.year + 1}-01",
                    day=TODAY.isoformat(), name="Trop tôt")
    assert "flash-error" in response.text
    assert "page Mois" in response.text


def test_nothing_can_be_added_to_a_past_day(client, data_path):
    """Un jour passé se relit mais ne reçoit plus d'entrées."""
    yesterday = TODAY - timedelta(days=1)
    seed(data_path, yesterday, "Écrite hier")
    page = client.get(f"/day/{yesterday.isoformat()}").text
    assert "Jour passé" in page
    assert "composer" not in page.split('id="contenu"')[1].split("</main>")[0]
    assert "Écrite hier" in page
    response = add(client, key=yesterday.isoformat(), name="Trop tard")
    assert "date passée" in response.text
    assert load_journal(data_path).find_by_name("Trop tard") == []


def test_nothing_can_be_added_to_a_past_month(client, data_path):
    """Un mois passé, ou un jour passé du mois, ne reçoit plus rien."""
    last_month = date(TODAY.year, TODAY.month, 1) - timedelta(days=1)
    key = last_month.strftime("%Y-%m")
    page = client.get(f"/month/{key}").text
    assert "Mois passé" in page
    response = add(client, where="month", key=key, name="Trop tard")
    assert "date passée" in response.text
    if TODAY.day > 1:
        response = add(client, where="month", key=MONTH_KEY,
                       day=date(TODAY.year, TODAY.month, 1).isoformat(),
                       name="Le 1er")
        assert "date passée" in response.text
        response = add(client, where="month",
                       key=date(TODAY.year, TODAY.month, 1).isoformat(),
                       name="Le 1er aussi")
        assert "date passée" in response.text
    # Le mois en cours, sans jour précis, reste possible.
    add(client, where="month", key=MONTH_KEY, name="Ce mois-ci")
    assert load_journal(data_path).find_by_name("Ce mois-ci")


def test_no_migration_or_planning_into_the_past(client, data_path):
    """Reporter ou planifier vise toujours aujourd'hui ou plus tard."""
    old = seed(data_path, TODAY - timedelta(days=5), "Ancienne")
    response = post(client, f"/entry/{old.id}/migrate",
                    target=(TODAY - timedelta(days=1)).isoformat())
    assert "date passée" in response.text
    response = post(client, f"/entry/{old.id}/schedule", target=MONTH_KEY)
    assert "mois à venir" in response.text
    old_day = (TODAY - timedelta(days=5)).isoformat()
    response = post(client, f"/day/{old_day}/migrate",
                    target=(TODAY - timedelta(days=1)).isoformat())
    assert "date passée" in response.text
    response = post(client, f"/day/{old_day}/catch-up")
    assert "date passée" in response.text
    post(client, f"/entry/{old.id}/migrate", target=TODAY.isoformat())
    assert load_journal(data_path).find_entry(old.id).status \
        == TaskStatus.MIGRATED


def test_past_entry_edits_title_description_and_type(client, data_path):
    """Sur une entrée passée : titre, description et type seulement."""
    old = seed(data_path, TODAY - timedelta(days=1), "Ancienne")
    page = client.get(f"/day/{(TODAY - timedelta(days=1)).isoformat()}").text
    assert 'name="type"' in page
    assert 'name="signifier"' not in page
    post(client, f"/entry/{old.id}/edit", name="Corrigée",
         description="Précision", type="note", signifier="PRIORITY")
    entry = load_journal(data_path).find_entry(old.id)
    assert (entry.name, entry.description, entry.KIND) == (
        "Corrigée", "Précision", "note")
    assert entry.signifier.name == "NONE"


def test_change_type_from_the_interface(client, data_path):
    """Le formulaire Modifier change le type d'une entrée du jour."""
    add(client, type="note", name="Idée")
    note = load_journal(data_path).get_daily_log(TODAY).entries[0]
    post(client, f"/entry/{note.id}/edit", name="Idée", type="event",
         signifier="NONE")
    entry = load_journal(data_path).find_entry(note.id)
    assert entry.KIND == "event"
    post(client, f"/entry/{note.id}/edit", name="Idée", type="task",
         signifier="NONE")
    post(client, f"/entry/{note.id}/complete")
    response = post(client, f"/entry/{note.id}/edit", name="Idée",
                    type="note", signifier="NONE")
    assert "garde son type" in response.text


def test_past_rule_for_month_and_collection_entries(client, data_path):
    """Mois passé : signifiant figé ; collection : jamais « passée »."""
    from bujo import BulletJournal, Task, save_journal

    last_month = date(TODAY.year, TODAY.month, 1) - timedelta(days=1)
    journal = BulletJournal()
    first_of_last_month = date(last_month.year, last_month.month, 1)
    old = Task("Du mois dernier", "", first_of_last_month)
    journal.add_monthly_entry(old)
    journal.create_collection("Lecture")
    book = journal.add_task("Lire Dune", "", TODAY - timedelta(days=30))
    journal.remove_entry(book.id)
    journal.add_to_collection("Lecture", book)
    save_journal(journal, data_path)

    post(client, f"/entry/{old.id}/edit", name="Du mois dernier",
         signifier="PRIORITY")
    post(client, f"/entry/{book.id}/edit", name="Lire Dune",
         signifier="PRIORITY")
    journal = load_journal(data_path)
    assert journal.find_entry(old.id).signifier.name == "NONE"
    assert journal.find_entry(book.id).signifier.name == "PRIORITY"
