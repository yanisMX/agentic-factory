"""v2, ticket 10 : dépôt socle du serveur (frontière de sécurité).

Ticket 11 : le <site>.caddy arrive par le commit déployé, jamais par stdin ; la commande
forcée fixe aussi le dépôt du site. Faux serveur : tests/socle_fakes.py.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from socle_fakes import caddy_files, calls, commit, make_server, run_entry, site_remote

from factory.cli import main

KEY_DEMO = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDemoDemoDemoDemoDemoDemoDemoDemoDemoDemo0 demo"
KEY_BLOG = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBlogBlogBlogBlogBlogBlogBlogBlogBlogBlog0 blog"
KEY_SOCLE = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAISocleSocleSocleSocleSocleSocleSocleSocle0 socle"
SITES = f"""# Sites du serveur
domain: example.com
email: admin@example.com
socle_key: {KEY_SOCLE}
sites:
  - name: demo
    subdomain: demo
    repo: owner/demo
    deploy_key: {KEY_DEMO}
  - name: blog
    subdomain: journal
    repo: owner/blog
    deploy_key: {KEY_BLOG}
"""
DEMO_CADDY = "demo.{$SITES_DOMAIN} {\n\treverse_proxy demo:8000\n}\n"
ARGS = ["demo", "demo", "owner/demo"]


@pytest.fixture
def socle(tmp_path: Path) -> Path:
    root = tmp_path / "socle"
    root.mkdir()
    assert main(["init", "--socle", "--repo", "owner/socle", "--project", str(root)]) == 0
    (root / "sites.yml").write_text(SITES)
    return root


@pytest.fixture
def server(tmp_path: Path, socle: Path) -> Path:
    return make_server(tmp_path, socle)


@pytest.fixture
def remote(tmp_path: Path) -> Path:
    return site_remote(tmp_path, "owner/demo", {"demo.caddy": DEMO_CADDY, ".env.example": ""})


def deploy_caddy(server: Path, remote: Path, content: str) -> subprocess.CompletedProcess[str]:
    """Pousse un <site>.caddy sur main et déploie ce commit."""
    sha = commit(remote, {"demo.caddy": content})
    return run_entry(server, ARGS, sha)


def render(socle: Path, what: str, sites: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(socle / "scripts" / "render_sites.py"), what],
        input=sites, capture_output=True, text=True, check=False,
    )  # fmt: skip


def test_critere_1_une_ligne_de_sites_yml_donne_une_cle_bridee_a_ce_site(socle: Path) -> None:
    result = render(socle, "keys", SITES)
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0] == f'restrict,command="/home/deploy/bin/socle-apply" {KEY_SOCLE}'
    site = 'restrict,command="/home/deploy/bin/site-deploy'
    assert f'{site} demo demo owner/demo" {KEY_DEMO}' in lines
    assert f'{site} blog journal owner/blog" {KEY_BLOG}' in lines
    assert len(lines) == 3


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (KEY_DEMO, f'command="/bin/sh" {KEY_DEMO}'),  # options injectées dans authorized_keys
        (KEY_DEMO, KEY_BLOG),  # même clé pour deux sites : l'une déploierait l'autre
        (KEY_DEMO, KEY_SOCLE),  # la clé d'un site ne peut pas être celle du socle
        ("name: demo", "name: blog"),  # nom en double
        ("name: demo", "name: ../demo"),
        ("subdomain: demo", "subdomain: journal"),  # sous-domaine en double
        ("repo: owner/demo", "repo: owner/demo x"),  # espace : un argument de plus
        ("repo: owner/demo", 'repo: owner/de"mo'),
    ],
)
def test_critere_1_sites_yml_dangereux_est_refuse(socle: Path, old: str, new: str) -> None:
    result = render(socle, "keys", SITES.replace(old, new, 1))
    assert result.returncode != 0 and result.stdout == ""


def test_critere_1_la_cle_d_un_site_refuse_de_deployer_un_autre_site(
    server: Path, remote: Path
) -> None:
    before = caddy_files(server)
    other = "journal.{$SITES_DOMAIN} {\n\trespond pirate\n}\n"
    assert deploy_caddy(server, remote, other).returncode != 0
    assert caddy_files(server) == before


def test_critere_2_le_point_d_entree_n_ecrit_que_son_fichier(server: Path, remote: Path) -> None:
    before = caddy_files(server)
    result = deploy_caddy(server, remote, DEMO_CADDY)
    assert result.returncode == 0, result.stderr
    after = caddy_files(server)
    assert after.pop("demo.caddy") == DEMO_CADDY
    assert after == before
    assert "caddy reload" in calls(server)


def test_critere_2_les_placeholders_de_caddy_restent_permis(server: Path, remote: Path) -> None:
    content = (
        "# commentaire\ndemo.{$SITES_DOMAIN} {\n"
        "\theader X-Host {http.request.host}\n"
        "\thandle /api/* {\n\t\treverse_proxy demo:8000\n\t}\n}\n"
    )
    result = deploy_caddy(server, remote, content)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "content",
    [
        DEMO_CADDY + "journal.{$SITES_DOMAIN} {\n}\n",  # un 2e bloc au niveau racine
        DEMO_CADDY + "\tjournal.example.com {\n}\n",  # un 2e bloc indenté
        "demo.{$SITES_DOMAIN} {\n\timport /etc/caddy/sites/blog.caddy\n}\n",
        "{\n\tdebug\n}\n" + DEMO_CADDY,  # options globales
        # Accolades que Caddy ne lit pas comme structure : le contrôle ne doit pas s'y tromper.
        'demo.{$SITES_DOMAIN} {\n\trespond "{"\n}\njournal.example.com {\n}\n}\n',
        'demo.{$SITES_DOMAIN} {\n\trespond "#}"\n}\n',
        "demo.{$SITES_DOMAIN} {\n\trespond <<TXT\n}\nTXT\n}\n",
        "demo.{$SITES_DOMAIN} {\n}\nrespond pirate\n",  # directive au niveau racine
    ],
)
def test_critere_2_un_fichier_qui_deborde_de_son_site_est_refuse(
    server: Path, remote: Path, content: str
) -> None:
    before = caddy_files(server)
    result = deploy_caddy(server, remote, content)
    assert result.returncode != 0
    assert "doit tenir dans le seul bloc" in result.stderr
    assert caddy_files(server) == before
    assert "compose" not in calls(server)  # refusé avant de toucher aux conteneurs


@pytest.mark.parametrize(
    "args",
    [
        ["../blog", "demo", "owner/demo"],
        ["demo", "demo"],
        ["demo", "demo", "owner/demo", "x"],
        ["demo", "demo", "owner/../x"],
    ],
)
def test_critere_2_des_arguments_forces_invalides_sont_refuses(
    server: Path, remote: Path, args: list[str]
) -> None:
    sha = commit(remote, {})
    before = caddy_files(server)
    assert run_entry(server, args, sha).returncode != 0
    assert caddy_files(server) == before


def test_critere_3_un_caddy_invalide_echoue_et_garde_la_configuration(
    server: Path, remote: Path
) -> None:
    assert deploy_caddy(server, remote, DEMO_CADDY).returncode == 0
    reloads = calls(server).count("caddy reload")
    broken = "demo.{$SITES_DOMAIN} {\n\tINVALIDE\n}\n"
    result = deploy_caddy(server, remote, broken)
    assert result.returncode != 0
    assert (server / "caddy" / "sites" / "demo.caddy").read_text() == DEMO_CADDY
    assert calls(server).count("caddy reload") == reloads  # aucun rechargement


def test_critere_4_les_abus_de_la_cle_sont_rejouables(server: Path, socle: Path) -> None:
    fake_ssh = server / "bin" / "ssh"
    # Faux ssh : -N (tunnel) et -t (PTY) sont refusés comme le ferait `restrict` ; sinon la
    # commande demandée passe au point d'entrée, comme le ferait la commande forcée.
    fake_ssh.write_text(
        "#!/usr/bin/env bash\n"
        'for a in "$@"; do case "$a" in -N|-tt|-t) echo refus >&2; exit 255;; esac; done\n'
        'cmd=""; [ $# -gt 2 ] && cmd="${@: -1}"\n'
        f'SSH_ORIGINAL_COMMAND="$cmd" exec bash "{server}/bin/site-deploy" {" ".join(ARGS)}\n'
    )
    fake_ssh.chmod(0o755)
    env = {**os.environ, "PATH": f"{server / 'bin'}:{os.environ['PATH']}"}
    result = subprocess.run(
        ["bash", str(socle / "scripts" / "verify-site-key.sh"), "deploy@srv", "cle", "demo"],
        capture_output=True, text=True, env=env, check=False,
    )  # fmt: skip
    assert result.returncode == 0, result.stdout + result.stderr
    for attempt in ("shell", "commande piégée", "PTY", "tunnel", "autre site", "hors de main"):
        assert attempt in result.stdout, attempt


def test_le_socle_pose_cloud_init_caddy_partage_et_pipeline(socle: Path) -> None:
    cloud = (socle / "cloud-init.yml").read_text()
    for needed in ("name: deploy", "disable_root: true", "ssh_pwauth: false", "docker-ce"):
        assert needed in cloud, needed
    for port in ("22/tcp", "80/tcp", "443/tcp"):
        assert port in cloud, port
    apply = (socle / "bin" / "socle-apply").read_text()
    indented = "".join(f"      {line}\n" if line else "\n" for line in apply.splitlines())
    assert indented in cloud  # copie identique, installée au premier démarrage
    assert "https://github.com/owner/socle.git" in apply
    compose = (socle / "compose.yml").read_text()
    assert '"80:80"' in compose and '"443:443"' in compose and "external: true" in compose
    assert "import /etc/caddy/sites/*.caddy" in (socle / "caddy" / "Caddyfile").read_text()
    workflow = (socle / ".github" / "workflows" / "apply.yml").read_text()
    assert "branches: [main]" in workflow and "contents: read" in workflow
    assert "pull_request" not in workflow and "uses:" not in workflow
