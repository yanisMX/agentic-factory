"""v2, ticket 10 : dépôt socle du serveur (frontière de sécurité).

Les scripts posés tournent ici sur des dossiers temporaires : un faux `caddy` remplace le
conteneur, un faux `flock` le verrou (absent de macOS), un faux `ssh` la connexion.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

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
    deploy_key: {KEY_DEMO}
  - name: blog
    subdomain: journal
    deploy_key: {KEY_BLOG}
"""
DEMO_CADDY = "demo.{$SITES_DOMAIN} {\n\treverse_proxy demo:8000\n}\n"
FAKE_CADDY = """#!/usr/bin/env bash
# validate --config X : refuse si un fichier du dossier de X contient INVALIDE.
if [ "$1" = validate ]; then
  config="${@: -1}"
  ! grep -rq INVALIDE "$(dirname "$config")"
  exit
fi
echo "$*" >> "$(dirname "$0")/caddy.log"
"""


@pytest.fixture
def socle(tmp_path: Path) -> Path:
    root = tmp_path / "socle"
    root.mkdir()
    assert main(["init", "--socle", "--repo", "owner/socle", "--project", str(root)]) == 0
    (root / "sites.yml").write_text(SITES)
    return root


@pytest.fixture
def server(tmp_path: Path, socle: Path) -> Path:
    """Arborescence du serveur, et le point d'entrée réglé sur elle."""
    srv = tmp_path / "srv"
    (srv / "caddy" / "sites").mkdir(parents=True)
    (srv / "caddy" / "Caddyfile").write_text((socle / "caddy" / "Caddyfile").read_text())
    (srv / "caddy" / "sites" / "blog.caddy").write_text("journal.{$SITES_DOMAIN} {\n}\n")
    fake = srv / "bin"
    fake.mkdir()
    (fake / "caddy").write_text(FAKE_CADDY)
    (fake / "flock").write_text("#!/bin/sh\nexit 0\n")
    for tool in ("caddy", "flock"):
        (fake / tool).chmod(0o755)
    script = (socle / "bin" / "site-deploy").read_text()
    script = script.replace('SOCLE_ROOT="/home/deploy/socle"', f'SOCLE_ROOT="{srv}"')
    script = script.replace('CADDY_ROOT="/etc/caddy"', f'CADDY_ROOT="{srv / "caddy"}"')
    script = script.replace(
        'caddy() { docker exec socle-caddy caddy "$@"; }', f'caddy() {{ "{fake}/caddy" "$@"; }}'
    )
    (fake / "site-deploy").write_text(script)
    return srv


def entry(
    server: Path, args: list[str], command: str, stdin: str
) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PATH": f"{server / 'bin'}:{os.environ['PATH']}"}
    env["SSH_ORIGINAL_COMMAND"] = command
    return subprocess.run(
        ["bash", str(server / "bin" / "site-deploy"), *args],
        input=stdin, capture_output=True, text=True, env=env, check=False,
    )  # fmt: skip


def render(socle: Path, what: str, sites: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(socle / "scripts" / "render_sites.py"), what],
        input=sites, capture_output=True, text=True, check=False,
    )  # fmt: skip


def sites_snapshot(server: Path) -> dict[str, str]:
    return {p.name: p.read_text() for p in (server / "caddy" / "sites").iterdir()}


def test_critere_1_une_ligne_de_sites_yml_donne_une_cle_bridee_a_ce_site(socle: Path) -> None:
    result = render(socle, "keys", SITES)
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert lines[0] == f'restrict,command="/home/deploy/bin/socle-apply" {KEY_SOCLE}'
    assert f'restrict,command="/home/deploy/bin/site-deploy demo demo" {KEY_DEMO}' in lines
    assert f'restrict,command="/home/deploy/bin/site-deploy blog journal" {KEY_BLOG}' in lines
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
    ],
)
def test_critere_1_sites_yml_dangereux_est_refuse(socle: Path, old: str, new: str) -> None:
    result = render(socle, "keys", SITES.replace(old, new, 1))
    assert result.returncode != 0 and result.stdout == ""


def test_critere_1_la_cle_d_un_site_refuse_de_deployer_un_autre_site(server: Path) -> None:
    before = sites_snapshot(server)
    other = "journal.{$SITES_DOMAIN} {\n\trespond pirate\n}\n"
    assert entry(server, ["demo", "demo"], "caddy", other).returncode != 0
    assert entry(server, ["demo", "demo"], "caddy blog", DEMO_CADDY).returncode != 0
    assert sites_snapshot(server) == before


def test_critere_2_les_placeholders_de_caddy_restent_permis(server: Path) -> None:
    content = (
        "# commentaire\ndemo.{$SITES_DOMAIN} {\n"
        "\theader X-Host {http.request.host}\n"
        "\thandle /api/* {\n\t\treverse_proxy demo:8000\n\t}\n}\n"
    )
    result = entry(server, ["demo", "demo"], "caddy", content)
    assert result.returncode == 0, result.stderr


def test_critere_2_le_point_d_entree_n_ecrit_que_son_fichier(server: Path) -> None:
    before = sites_snapshot(server)
    result = entry(server, ["demo", "demo"], "caddy", DEMO_CADDY)
    assert result.returncode == 0, result.stderr
    after = sites_snapshot(server)
    assert after.pop("demo.caddy") == DEMO_CADDY
    assert after == before
    assert "reload" in (server / "bin" / "caddy.log").read_text()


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
    server: Path, content: str
) -> None:
    before = sites_snapshot(server)
    assert entry(server, ["demo", "demo"], "caddy", content).returncode != 0
    assert sites_snapshot(server) == before


@pytest.mark.parametrize("args", [["../blog", "demo"], ["demo"], ["demo", "demo", "x"]])
def test_critere_2_des_arguments_forces_invalides_sont_refuses(
    server: Path, args: list[str]
) -> None:
    before = sites_snapshot(server)
    assert entry(server, args, "caddy", DEMO_CADDY).returncode != 0
    assert sites_snapshot(server) == before


def test_critere_3_un_caddy_invalide_echoue_et_garde_la_configuration(server: Path) -> None:
    assert entry(server, ["demo", "demo"], "caddy", DEMO_CADDY).returncode == 0
    reloads = (server / "bin" / "caddy.log").read_text()
    broken = "demo.{$SITES_DOMAIN} {\n\tINVALIDE\n}\n"
    result = entry(server, ["demo", "demo"], "caddy", broken)
    assert result.returncode != 0
    assert (server / "caddy" / "sites" / "demo.caddy").read_text() == DEMO_CADDY
    assert (server / "bin" / "caddy.log").read_text() == reloads  # aucun rechargement


def test_critere_4_les_abus_de_la_cle_sont_rejouables(server: Path, socle: Path) -> None:
    fake_ssh = server / "bin" / "ssh"
    # Faux ssh : -N (tunnel) et -t (PTY) sont refusés comme le ferait `restrict` ; sinon la
    # commande demandée passe au point d'entrée, comme le ferait la commande forcée.
    fake_ssh.write_text(
        "#!/usr/bin/env bash\n"
        'for a in "$@"; do case "$a" in -N|-tt|-t) echo refus >&2; exit 255;; esac; done\n'
        'cmd=""; [ $# -gt 2 ] && cmd="${@: -1}"\n'
        f'SSH_ORIGINAL_COMMAND="$cmd" exec bash "{server}/bin/site-deploy" demo demo\n'
    )
    fake_ssh.chmod(0o755)
    env = {**os.environ, "PATH": f"{server / 'bin'}:{os.environ['PATH']}"}
    result = subprocess.run(
        ["bash", str(socle / "scripts" / "verify-site-key.sh"), "deploy@srv", "cle", "demo"],
        capture_output=True, text=True, env=env, check=False,
    )  # fmt: skip
    assert result.returncode == 0, result.stdout + result.stderr
    for attempt in ("shell", "commande piégée", "PTY", "tunnel", "autre site"):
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
