"""Leçon 660c65 : un site public ne publie jamais l'hôte du serveur enregistré."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import git
from test_v2_deploiement import fake_calls
from test_v2_deploiement import published as published  # fixture partagée

from factory.cli import main

IP = "1.2.3.4"


@pytest.fixture
def server(published: Path, tmp_path: Path) -> Path:
    """Serveur enregistré une fois par factory site server."""
    known = tmp_path / "keyscan"
    known.write_text(f"{IP} ssh-ed25519 AAAA\n")
    assert main(["site", "server", "--host", f"deploy@{IP}", "--known-hosts", str(known)]) == 0
    return published


def commit(project: Path, name: str, text: str, message: str = "note") -> None:
    (project / name).write_text(text)
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", message)


def publish(project: Path) -> int:
    return main(["publish", "demo", "--project", str(project)])


def test_l_hote_dans_un_fichier_bloque_la_publication(
    server: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    commit(server, "notes.md", f"serveur de production : deploy@{IP}\n")
    assert publish(server) == 1
    assert "gh repo edit" not in fake_calls(server, tmp_path)
    assert "historique" in capsys.readouterr().err


def test_l_hote_retire_ensuite_reste_dans_l_historique_et_bloque(
    server: Path, tmp_path: Path
) -> None:
    commit(server, "notes.md", f"serveur {IP}\n")
    commit(server, "notes.md", "serveur enregistré\n")
    assert publish(server) == 1
    assert "gh repo edit" not in fake_calls(server, tmp_path)


def test_l_hote_dans_un_message_de_commit_bloque(server: Path, tmp_path: Path) -> None:
    commit(server, "notes.md", "rien\n", message=f"déploiement sur {IP}")
    assert publish(server) == 1


def test_le_refus_est_au_journal_sans_l_hote(server: Path) -> None:
    commit(server, "notes.md", f"serveur {IP}\n")
    assert publish(server) == 1
    journal = (server / "docs" / "journal.md").read_text()
    assert "reste privé" in journal and journal.count(IP) == 0


def test_sans_l_hote_dans_l_historique_la_publication_passe(server: Path, tmp_path: Path) -> None:
    commit(server, "notes.md", "serveur enregistré\n")
    assert publish(server) == 0
    assert "--visibility public" in fake_calls(server, tmp_path)
