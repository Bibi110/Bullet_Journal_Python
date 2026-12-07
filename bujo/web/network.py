"""Outils réseau : adresse locale de l'ordinateur et QR code d'accès."""

import io
import socket

import segno


def local_ip() -> str:
    """Retourne l'adresse IP de l'ordinateur sur le réseau local.

    C'est l'adresse qu'un téléphone connecté au même Wi-Fi doit utiliser
    pour joindre le journal.

    La technique : ouvrir une socket UDP « vers » une adresse publique.
    Aucun paquet n'est envoyé (UDP n'établit pas de connexion), mais le
    système choisit l'interface réseau qui servirait, ce qui donne son
    adresse.

    Returns:
        L'adresse IPv4 locale, ou ``"127.0.0.1"`` si l'ordinateur n'est
        connecté à aucun réseau.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def qr_svg(text: str) -> str:
    """Génère le QR code d'un texte au format SVG.

    Args:
        text: texte à encoder, en général une adresse web.

    Returns:
        Le code SVG, à insérer tel quel dans une page HTML. Les modules
        du QR code utilisent ``currentColor`` : ils prennent la couleur
        du texte de la page.
    """
    buffer = io.BytesIO()
    segno.make(text, error="m").save(
        buffer, kind="svg", scale=8, border=2, dark="#000",
        light=None, xmldecl=False, svgns=True, omitsize=True,
    )
    # segno n'accepte que des couleurs fixes : le noir est remplacé après
    # coup pour que le QR code suive le thème clair ou sombre.
    svg = buffer.getvalue().decode("utf-8")
    return svg.replace('stroke="#000"', 'stroke="currentColor"')
