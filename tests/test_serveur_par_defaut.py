"""Serveur par défaut : l'hôte et les clés du serveur s'enregistrent une fois pour tous."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from conftest import ProjectFactory, T

from factory.cli import main

HOST = "deploy@1.2.3.4"
KEYS = "1.2.3.4 ssh-ed25519 AAAA\n"


@pytest.fixture
def project(make_project: ProjectFactory, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    project = make_project(T("01", status="done"))
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    # Le faux gh garde aussi la valeur reçue sur l'entrée standard (secret posé).
    gh.write_text(
        "#!/usr/bin/env bash\n"
        f'echo "gh $*" >> "{bin_dir}/calls.log"\n'
        f'if [ "$1" = secret ]; then cat > "{bin_dir}/$3"; fi\n'
    )
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    return project


def config_file() -> Path:
    return Path(os.environ["XDG_CONFIG_HOME"]) / "agentic-factory" / "config.toml"


def keyscan(tmp_path: Path) -> Path:
    known = tmp_path / "keyscan"
    known.write_text(KEYS)
    return known


def test_site_server_enregistre_l_hote_et_les_cles(project: Path, tmp_path: Path) -> None:
    args = ["site", "server", "--host", HOST, "--known-hosts", str(keyscan(tmp_path))]
    assert main([*args, "--project", str(project)]) == 0
    (tmp_path / "keyscan").unlink()  # la copie enregistrée ne dépend plus du fichier donné
    assert HOST in config_file().read_text()


def test_site_setup_sans_hote_prend_le_serveur_enregistre(project: Path, tmp_path: Path) -> None:
    args = ["site", "server", "--host", HOST, "--known-hosts", str(keyscan(tmp_path))]
    assert main([*args, "--project", str(project)]) == 0
    (tmp_path / "keyscan").unlink()
    assert main(["site", "setup", "owner/demo", "--project", str(project)]) == 0
    bin_dir = tmp_path / "fakebin"
    assert (bin_dir / "DEPLOY_HOST").read_text() == HOST
    assert (bin_dir / "DEPLOY_KNOWN_HOSTS").read_text() == KEYS


def test_site_setup_sans_hote_ni_serveur_enregistre_est_refuse(
    project: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["site", "setup", "owner/demo", "--project", str(project)]) == 1
    assert "factory site server" in capsys.readouterr().err
    assert not (tmp_path / "fakebin" / "calls.log").exists()


def test_un_hote_donne_l_emporte_sur_le_serveur_enregistre(project: Path, tmp_path: Path) -> None:
    args = ["site", "server", "--host", HOST, "--known-hosts", str(keyscan(tmp_path))]
    assert main([*args, "--project", str(project)]) == 0
    other = tmp_path / "other"
    other.write_text("5.6.7.8 ssh-ed25519 BBBB\n")
    setup = ["site", "setup", "owner/demo", "--host", "deploy@5.6.7.8", "--known-hosts", str(other)]
    assert main([*setup, "--project", str(project)]) == 0
    assert (tmp_path / "fakebin" / "DEPLOY_HOST").read_text() == "deploy@5.6.7.8"


def test_le_serveur_enregistre_garde_le_coffre_configure(project: Path, tmp_path: Path) -> None:
    config_file().parent.mkdir(parents=True, exist_ok=True)
    config_file().write_text('vault = "/tmp/coffre"\n')
    args = ["site", "server", "--host", HOST, "--known-hosts", str(keyscan(tmp_path))]
    assert main([*args, "--project", str(project)]) == 0
    text = config_file().read_text()
    assert 'vault = "/tmp/coffre"' in text and HOST in text


def test_site_server_refuse_un_hote_invalide(project: Path, tmp_path: Path) -> None:
    args = ["site", "server", "--host", "pas un hôte", "--known-hosts", str(keyscan(tmp_path))]
    assert main([*args, "--project", str(project)]) == 1
    assert not config_file().exists()
