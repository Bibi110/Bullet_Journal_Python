"""Lancement en un clic : serveur accessible au réseau et navigateur ouvert.

C'est ce module qu'appellent les fichiers ``Lancer BuJo.bat`` (Windows)
et ``lancer.command`` / ``lancer.sh`` (macOS, Linux), et la commande
``bujo-start``.
"""

import os
import socket
import threading
import webbrowser

from bujo.web.network import local_ip

DEFAULT_PORT: int = 8000


def is_running(port: int) -> bool:
    """Indique si un serveur répond déjà sur un port de l'ordinateur.

    Args:
        port: port à tester.

    Returns:
        ``True`` si une connexion locale sur ce port aboutit.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def banner(port: int, ip: str) -> str:
    """Construit le message affiché au démarrage.

    Args:
        port: port d'écoute.
        ip: adresse de l'ordinateur sur le réseau local.

    Returns:
        Le texte qui indique les adresses à ouvrir sur l'ordinateur et
        sur le téléphone, et comment arrêter.
    """
    line = "-" * 56
    return "\n".join([
        line,
        "  Bullet Journal est lancé.",
        "",
        f"  Sur cet ordinateur : http://localhost:{port}",
        f"  Sur le téléphone   : http://{ip}:{port}",
        "                       (même Wi-Fi ; QR code dans la page",
        "                        « Sur mon téléphone » du journal)",
        "",
        "  Laisser cette fenêtre ouverte. Fermer la fenêtre ou",
        "  appuyer sur Ctrl+C arrête le journal.",
        line,
    ])


def main() -> None:  # pragma: no cover - démarre un serveur bloquant
    """Démarre le journal pour tous les appareils et ouvre le navigateur.

    Si le journal tourne déjà (double-clic répété), la fonction ouvre
    simplement le navigateur au lieu de lancer un second serveur, qui
    échouerait faute de port libre.
    """
    from waitress import serve

    from bujo.web.app import create_app

    port = int(os.environ.get("BUJO_PORT", DEFAULT_PORT))
    url = f"http://localhost:{port}"
    if is_running(port):
        print(f"Le journal tourne déjà : ouverture de {url}")
        webbrowser.open(url)
        return

    print(banner(port, local_ip()), flush=True)
    os.environ["BUJO_HOST"] = "0.0.0.0"
    app = create_app(log_dir=os.environ.get("BUJO_LOG_DIR", "logs"))
    # Le navigateur s'ouvre une seconde après le démarrage du serveur,
    # pour que la page soit prête quand il la demande.
    threading.Timer(1.0, webbrowser.open, args=[url]).start()
    serve(app, host="0.0.0.0", port=port)


if __name__ == "__main__":  # pragma: no cover
    main()
