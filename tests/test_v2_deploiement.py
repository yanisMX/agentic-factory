"""v2, ticket 11 : déploiement du site et passage en public (frontière de sécurité)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git
from socle_fakes import TOKEN, caddy_files, calls, commit, make_server, run_entry, site_remote

from factory.cli import main

ARGS = ["demo", "demo", "owner/demo"]
DEMO_CADDY = "demo.{$SITES_DOMAIN} {\n\treverse_proxy demo:8000\n}\n"
FILES = {"demo.caddy": DEMO_CADDY, ".env.example": "# Variables du site\nAPI_KEY=\n"}


@pytest.fixture
def site(tmp_path: Path) -> Path:
    project = tmp_path / "demo"
    project.mkdir()
    assert main(["init", "--site", "demo", "--project", str(project)]) == 0
    return project


@pytest.fixture
def server(tmp_path: Path) -> Path:
    socle = tmp_path / "socle"
    socle.mkdir()
    assert main(["init", "--socle", "--repo", "owner/socle", "--project", str(socle)]) == 0
    return make_server(tmp_path, socle)


@pytest.fixture
def remote(tmp_path: Path) -> Path:
    return site_remote(tmp_path, "owner/demo", FILES)


def head(remote: Path) -> str:
    return git(remote, "rev-parse", "main")


def deployed(server: Path) -> str:
    path = server / "apps" / ".demo-deployed"
    return path.read_text().strip() if path.exists() else ""


# --- Critères 1 et 2 : le workflow ---------------------------------------------------------


def test_critere_1_le_deploiement_suit_un_push_de_main_du_depot(site: Path) -> None:
    workflow = (site / ".github" / "workflows" / "deploy.yml").read_text()
    assert "workflow_run:" in workflow and "workflows: [CI]" in workflow
    assert "branches: [main]" in workflow
    assert "github.event.workflow_run.event == 'push'" in workflow
    assert "github.event.workflow_run.conclusion == 'success'" in workflow
    assert "contents: read" in workflow and "uses:" not in workflow
    assert "github.event.workflow_run.head_sha" in workflow


def test_critere_2_une_pr_venue_d_un_fork_ne_deploie_pas(site: Path) -> None:
    workflow = (site / ".github" / "workflows" / "deploy.yml").read_text()
    assert "github.event.workflow_run.head_repository.full_name == github.repository" in workflow
    assert "pull_request_target" not in workflow
    # Les secrets de déploiement ne partent jamais dans le .env du serveur.
    assert "DEPLOY_" in workflow and "grep -v '^DEPLOY_'" in workflow


def test_le_site_pose_compose_sans_port_sur_le_reseau_web(site: Path) -> None:
    compose = (site / "compose.yml").read_text()
    assert "name: demo" in compose and "external: true" in compose
    assert "aliases: [demo]" in compose and "ports:" not in compose
    assert (site / ".env.example").is_file()


# --- Le point d'entrée déploie un commit de main ---------------------------------------------


def test_un_commit_de_main_est_deploye_puis_verifie_en_https(server: Path, remote: Path) -> None:
    sha = head(remote)
    result = run_entry(server, ARGS, sha, f"{TOKEN}\nAPI_KEY=abc\n")
    assert result.returncode == 0, result.stderr
    log = calls(server)
    assert "docker compose -p demo" in log and "up -d --build" in log
    assert "https://demo.example.com/health" in log
    assert caddy_files(server)["demo.caddy"] == DEMO_CADDY
    assert (server / "apps" / "demo" / ".env").read_text() == "API_KEY=abc\n"
    assert deployed(server) == sha


def test_un_commit_hors_de_main_est_refuse(server: Path, remote: Path) -> None:
    sha = commit(remote, {"demo.caddy": DEMO_CADDY + "# pr\n"}, branch="pr")
    result = run_entry(server, ARGS, sha)
    assert result.returncode != 0 and "origin/main" in result.stderr
    assert "compose" not in calls(server)


def test_une_variable_inconnue_du_env_est_refusee(server: Path, remote: Path) -> None:
    result = run_entry(server, ARGS, head(remote), f"{TOKEN}\nDEPLOY_SSH_KEY=x\n")
    assert result.returncode != 0 and "DEPLOY_SSH_KEY" in result.stderr
    assert "compose" not in calls(server)


def test_un_commit_plus_ancien_que_la_prod_est_ignore(server: Path, remote: Path) -> None:
    old = head(remote)
    new = commit(remote, {"README.md": "v2\n"})
    assert run_entry(server, ARGS, new).returncode == 0
    result = run_entry(server, ARGS, old)
    assert result.returncode == 0 and "antérieur" in result.stdout
    assert deployed(server) == new


def test_health_rouge_fait_echouer_sans_retenir_le_commit(server: Path, remote: Path) -> None:
    (server / "bin" / "curl.fail").write_text("")
    result = run_entry(server, ARGS, head(remote))
    assert result.returncode != 0 and "/health" in result.stderr
    assert deployed(server) == ""


# --- Critères 3 et 4 : passage en public --------------------------------------------------


@pytest.fixture
def published(
    make_project: ProjectFactory, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    project = make_project(T("01", status="done"))
    spec = project / "docs" / "features" / "demo" / "spec.md"
    spec.write_text("# Spec\n\nVisibility: public\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "spec")
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    for tool in ("gh", "gitleaks"):
        script = bin_dir / tool
        script.write_text(
            "#!/usr/bin/env bash\n"
            f'echo "{tool} $*" >> "{bin_dir}/calls.log"\n'
            f'[ ! -e "{bin_dir}/{tool}.fail" ]\n'
        )
        script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    return project


def fake_calls(project: Path, tmp_path: Path) -> str:
    log = tmp_path / "fakebin" / "calls.log"
    return log.read_text() if log.exists() else ""


def test_critere_3_public_et_scan_vert_le_depot_passe_en_public(
    published: Path, tmp_path: Path
) -> None:
    assert main(["publish", "demo", "--project", str(published)]) == 0
    log = fake_calls(published, tmp_path)
    assert "gitleaks git" in log  # tout l'historique, journal compris
    assert log.index("gitleaks") < log.index("gh repo edit")
    assert "--visibility public" in log
    assert "passé en public" in (published / "docs" / "journal.md").read_text()


def test_critere_4_un_secret_trouve_le_depot_reste_prive(published: Path, tmp_path: Path) -> None:
    (tmp_path / "fakebin" / "gitleaks.fail").write_text("")
    assert main(["publish", "demo", "--project", str(published)]) == 1
    assert "gh repo edit" not in fake_calls(published, tmp_path)
    journal = (published / "docs" / "journal.md").read_text()
    assert "reste privé" in journal and "gitleaks" in journal


def test_un_depot_prive_n_est_pas_publie(published: Path, tmp_path: Path) -> None:
    spec = published / "docs" / "features" / "demo" / "spec.md"
    spec.write_text("# Spec\n\nVisibility: private\n")
    assert main(["publish", "demo", "--project", str(published)]) == 0
    assert fake_calls(published, tmp_path) == ""


# --- Préparation du dépôt du site ----------------------------------------------------------


def test_site_setup_cree_le_depot_prive_et_la_cle(
    published: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    known = tmp_path / "known_hosts"
    known.write_text("srv ssh-ed25519 AAAA\n")
    args = ["site", "setup", "owner/demo", "--host", "deploy@1.2.3.4"]
    assert main([*args, "--known-hosts", str(known), "--project", str(published)]) == 0
    log = fake_calls(published, tmp_path)
    assert "gh repo create owner/demo --private" in log
    for secret in ("DEPLOY_SSH_KEY", "DEPLOY_HOST", "DEPLOY_KNOWN_HOSTS"):
        assert f"gh secret set {secret} --repo owner/demo" in log, secret
    out = capsys.readouterr().out
    assert "repo: owner/demo" in out and "deploy_key: ssh-ed25519 " in out
    assert "PRIVATE KEY" not in out and not list(published.rglob("*deploy_key*"))


def test_site_setup_refuse_de_garder_la_cle_dans_le_projet(published: Path, tmp_path: Path) -> None:
    known = tmp_path / "known_hosts"
    known.write_text("srv ssh-ed25519 AAAA\n")
    args = ["site", "setup", "owner/demo", "--host", "deploy@1.2.3.4", "--known-hosts", str(known)]
    inside = published / "deploy_key"
    assert main([*args, "--keep-key", str(inside), "--project", str(published)]) == 1
    assert not inside.exists() and fake_calls(published, tmp_path) == ""
