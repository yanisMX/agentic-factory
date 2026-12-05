"""v2, ticket 12 : migration de kanban-agent et deux sites sur le socle (partie usine).

Le reste du ticket se vérifie sur le serveur, par la procédure du README du socle.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from socle_fakes import KEY_SOCLE, docker_calls, make_apply, run_apply

from factory.cli import main

KEY_KANBAN = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIKanbanKanbanKanbanKanbanKanbanKanban0 kanban"
KEY_DEMO = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDemoDemoDemoDemoDemoDemoDemoDemoDemoDemo0 demo"
SITES = f"""domain: 2-29-182-174.sslip.io
socle_key: {KEY_SOCLE}
sites:
  - name: kanban
    subdomain: kanban
    repo: owner/kanban-agent
    entry: kanban-deploy
    deploy_key: {KEY_KANBAN}
  - name: demo
    subdomain: demo
    repo: owner/demo
    deploy_key: {KEY_DEMO}
"""
HOOK = "#!/usr/bin/env bash\n# entrée propre de kanban\n"


@pytest.fixture
def socle(tmp_path: Path) -> Path:
    root = tmp_path / "socle"
    root.mkdir()
    assert main(["init", "--socle", "--repo", "owner/socle", "--project", str(root)]) == 0
    return root


def render(socle: Path, what: str, sites: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(socle / "scripts" / "render_sites.py"), what],
        input=sites, capture_output=True, text=True, check=False,
    )  # fmt: skip


def test_critere_1_un_site_a_entree_propre_garde_sa_commande_forcee(socle: Path) -> None:
    result = render(socle, "keys", SITES)
    assert result.returncode == 0, result.stderr
    assert f'restrict,command="/home/deploy/bin/kanban-deploy" {KEY_KANBAN}' in result.stdout
    assert 'site-deploy demo demo owner/demo"' in result.stdout
    assert render(socle, "entries", SITES).stdout == "kanban-deploy\n"


@pytest.mark.parametrize("entry", ["site-deploy", "socle-apply", "../x", "a b", "Kanban"])
def test_critere_1_une_entree_dangereuse_est_refusee(socle: Path, entry: str) -> None:
    result = render(socle, "keys", SITES.replace("entry: kanban-deploy", f"entry: {entry}"))
    assert result.returncode != 0 and result.stdout == ""


def test_critere_1_socle_apply_amorce_l_entree_sans_l_ecraser(tmp_path: Path) -> None:
    env = make_apply(tmp_path, SITES, {"bin/kanban-deploy": HOOK})
    result = run_apply(env)
    assert result.returncode == 0, result.stderr
    installed = env["home"] / "bin" / "kanban-deploy"
    assert installed.read_text() == HOOK
    # Ensuite, kanban met à jour sa propre entrée : socle-apply ne la remplace plus.
    installed.write_text("#!/usr/bin/env bash\n# version déployée par kanban\n")
    assert run_apply(env).returncode == 0
    assert "version déployée par kanban" in installed.read_text()


def test_critere_1_une_entree_absente_du_socle_est_refusee(tmp_path: Path) -> None:
    env = make_apply(tmp_path, SITES)
    result = run_apply(env)
    assert result.returncode != 0 and "kanban-deploy" in result.stderr
    assert (env["home"] / ".ssh" / "authorized_keys").read_text() == "ancienne\n"


def test_critere_1_le_reseau_web_n_ouvre_pas_internet_aux_sites(
    tmp_path: Path, socle: Path
) -> None:
    env = make_apply(tmp_path, SITES, {"bin/kanban-deploy": HOOK})
    assert run_apply(env).returncode == 0
    assert "network create --internal web" in docker_calls(env)
    compose = (socle / "compose.yml").read_text()
    assert "networks: [web, default]" in compose  # Caddy : ports et ACME par default
    site = tmp_path / "demo"
    site.mkdir()
    assert main(["init", "--site", "demo", "--project", str(site)]) == 0
    assert "      default:\n" in (site / "compose.yml").read_text()  # un site garde sa sortie


def test_critere_3_la_procedure_de_migration_est_ecrite(socle: Path) -> None:
    readme = (socle / "README.md").read_text()
    assert "## Nouveau serveur et migration" in readme
    for step in ("cloud-init.yml", "Apply", "entry:", "DEPLOY_HOST", "restore", "Firebase"):
        assert step in readme, step


def test_critere_2_le_socle_ne_demande_aucun_e_mail(socle: Path) -> None:
    # Let's Encrypt n'envoie plus d'avis d'expiration : l'adresse ne servait à rien.
    result = render(socle, "env", SITES)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "SITES_DOMAIN=2-29-182-174.sslip.io\n"
    assert render(socle, "env", "email: a@example.com\n" + SITES).returncode != 0
    for rel in ("caddy/Caddyfile", "compose.yml", "sites.yml"):
        assert "mail" not in (socle / rel).read_text().lower(), rel


def test_critere_2_verify_site_key_echoue_si_la_cle_n_atteint_pas_site_deploy(
    tmp_path: Path, socle: Path
) -> None:
    # Empreinte inconnue, mauvaise adresse : ssh échoue avant le point d'entrée, et chaque
    # « refus » ne prouverait rien. Le script doit le dire, et sortir en erreur.
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "ssh").write_text("#!/bin/sh\necho 'Host key verification failed.' >&2\nexit 255\n")
    (fake / "ssh").chmod(0o755)
    env = {**os.environ, "PATH": f"{fake}:{os.environ['PATH']}"}
    script = str(socle / "scripts" / "verify-site-key.sh")
    result = subprocess.run(
        ["bash", script, "deploy@srv", "cle", "demo", str(tmp_path / "known_hosts")],
        capture_output=True, text=True, env=env, check=False,
    )  # fmt: skip
    assert result.returncode != 0
    assert "n'atteint pas site-deploy" in result.stdout
