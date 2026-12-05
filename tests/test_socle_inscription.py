"""Inscription au socle : après le « oui », factory site setup inscrit le site dans sites.yml."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.cli import main

HEADER = (
    "# Sites du serveur.\n"
    "domain: 1-2-3-4.sslip.io\n"
    "socle_key: ssh-ed25519 AAAAsocle socle\n"
    "sites:\n"
)
OTHER = (
    "  - name: autre\n"
    "    subdomain: autre\n"
    "    repo: owner/autre\n"
    "    deploy_key: ssh-ed25519 AAAAautre autre-deploy\n"
)


@pytest.fixture
def project(make_project: ProjectFactory, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    project = make_project(T("01", status="done"))
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(f'#!/usr/bin/env bash\necho "gh $*" >> "{bin_dir}/calls.log"\n')
    gh.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    known = tmp_path / "keyscan"
    known.write_text("1.2.3.4 ssh-ed25519 AAAA\n")
    assert main(["site", "server", "--host", "deploy@1.2.3.4", "--known-hosts", str(known)]) == 0
    return project


def make_socle(tmp_path: Path, sites: str = "") -> Path:
    """Dépôt socle distant (nu), avec son sites.yml sur main."""
    work = tmp_path / "socle-work"
    work.mkdir()
    git(work, "init", "-q", "-b", "main")
    (work / "sites.yml").write_text(HEADER + sites)
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "socle")
    remote = tmp_path / "socle.git"
    subprocess.run(["git", "clone", "-q", "--bare", str(work), str(remote)], check=True)
    return remote


def remote_sites(remote: Path) -> str:
    return git(remote, "show", "main:sites.yml")


def set_socle(remote: Path) -> None:
    known = Path(os.environ["XDG_CONFIG_HOME"]) / "agentic-factory" / "server_known_hosts"
    args = ["site", "server", "--host", "deploy@1.2.3.4", "--known-hosts", str(known)]
    assert main([*args, "--socle", str(remote)]) == 0


def test_setup_inscrit_le_site_dans_le_socle(project: Path, tmp_path: Path) -> None:
    remote = make_socle(tmp_path, OTHER)
    set_socle(remote)
    assert main(["site", "setup", "owner/demo", "--project", str(project)]) == 0
    sites = remote_sites(remote)
    assert sites.startswith(HEADER + OTHER)  # le reste du fichier est intact
    assert "  - name: demo\n    subdomain: demo\n    repo: owner/demo\n" in sites
    assert "    deploy_key: ssh-ed25519 " in sites.split("name: demo", 1)[1]
    assert "demo" in git(remote, "log", "-1", "--format=%s", "main")
    assert "socle" in (project / "docs" / "journal.md").read_text()


def test_un_site_deja_inscrit_garde_un_seul_bloc_avec_la_nouvelle_cle(
    project: Path, tmp_path: Path
) -> None:
    old = (
        "  - name: demo\n"
        "    subdomain: demo\n"
        "    repo: owner/demo\n"
        "    deploy_key: ssh-ed25519 AAAAancienne demo-deploy\n"
    )
    remote = make_socle(tmp_path, old + OTHER)
    set_socle(remote)
    assert main(["site", "setup", "owner/demo", "--project", str(project)]) == 0
    sites = remote_sites(remote)
    assert sites.count("name: demo") == 1 and "AAAAancienne" not in sites
    assert OTHER in sites


def test_sans_socle_enregistre_le_bloc_est_seulement_affiche(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["site", "setup", "owner/demo", "--project", str(project)]) == 0
    assert "Bloc à ajouter" in capsys.readouterr().out


def test_un_socle_injoignable_affiche_le_bloc_et_echoue(
    project: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    set_socle(tmp_path / "absent.git")
    assert main(["site", "setup", "owner/demo", "--project", str(project)]) == 1
    captured = capsys.readouterr()
    assert "deploy_key: ssh-ed25519 " in captured.out  # le bloc reste disponible à la main
    assert "socle" in captured.err
