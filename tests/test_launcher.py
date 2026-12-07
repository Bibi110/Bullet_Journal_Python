"""Tests du lancement en un clic et des outils réseau."""

import socket

from bujo.web import launcher, network


def test_local_ip_returns_an_ipv4_address():
    """L'adresse locale est une adresse IPv4."""
    parts = network.local_ip().split(".")
    assert len(parts) == 4
    assert all(part.isdigit() for part in parts)


def test_local_ip_without_network(monkeypatch):
    """Sans réseau, l'adresse de la machine elle-même est rendue."""
    class NoNetwork(socket.socket):
        """Socket dont la connexion échoue toujours."""

        def connect(self, address):
            """Simule l'absence de réseau."""
            raise OSError("pas de réseau")

    monkeypatch.setattr(network.socket, "socket", NoNetwork)
    assert network.local_ip() == "127.0.0.1"


def test_qr_svg_follows_the_text_colour():
    """Le QR code est un SVG qui prend la couleur du texte."""
    svg = network.qr_svg("http://192.168.1.42:8000/")
    assert svg.startswith("<svg")
    assert 'stroke="currentColor"' in svg
    assert "#000" not in svg


def test_is_running_detects_a_listening_port():
    """Un port ouvert est détecté, un port libre ne l'est pas."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]
        assert launcher.is_running(port)
    assert not launcher.is_running(port)


def test_banner_gives_both_addresses():
    """Le message de démarrage donne l'adresse locale et réseau."""
    text = launcher.banner(8000, "192.168.1.42")
    assert "http://localhost:8000" in text
    assert "http://192.168.1.42:8000" in text
    assert "Ctrl+C" in text
