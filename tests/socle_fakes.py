"""Faux serveur pour les tests du socle (v2, tickets 10 et 11).

Les scripts posés tournent sur des dossiers temporaires : un dépôt git local tient lieu de
GitHub, et de faux `docker`, `caddy`, `curl` et `flock` (absent de macOS) remplacent le serveur.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from conftest import git

TOKEN = "t" * 30
FAKE_CADDY = """#!/usr/bin/env bash
# validate --config X : refuse si un fichier du dossier de X contient INVALIDE.
if [ "$1" = validate ]; then
  config="${@: -1}"
  ! grep -rq INVALIDE "$(dirname "$config")"
  exit
fi
echo "caddy $*" >> "$(dirname "$0")/calls.log"
"""
FAKE_DOCKER = """#!/usr/bin/env bash
# exec socle-caddy caddy ... : passe au faux caddy ; le reste est noté dans calls.log.
here="$(dirname "$0")"
if [ "$1" = exec ] && [ "$2" = socle-caddy ] && [ "$3" = caddy ]; then
  shift 3
  exec "$here/caddy" "$@"
fi
echo "docker $*" >> "$here/calls.log"
"""
FAKE_CURL = """#!/usr/bin/env bash
here="$(dirname "$0")"
echo "curl $*" >> "$here/calls.log"
[ ! -e "$here/curl.fail" ]
"""


def make_server(tmp: Path, socle: Path) -> Path:
    """Arborescence du serveur et point d'entrée réglé sur elle."""
    srv = tmp / "srv"
    (srv / "caddy" / "sites").mkdir(parents=True)
    (srv / "caddy" / "Caddyfile").write_text((socle / "caddy" / "Caddyfile").read_text())
    (srv / "caddy" / "sites" / "blog.caddy").write_text("journal.{$SITES_DOMAIN} {\n}\n")
    (srv / ".env").write_text("SITES_DOMAIN=example.com\nACME_EMAIL=a@example.com\n")
    fake = srv / "bin"
    fake.mkdir()
    tools = {"caddy": FAKE_CADDY, "docker": FAKE_DOCKER, "curl": FAKE_CURL}
    tools["flock"] = "#!/bin/sh\nexit 0\n"
    tools["sleep"] = "#!/bin/sh\nexit 0\n"
    for name, text in tools.items():
        (fake / name).write_text(text)
        (fake / name).chmod(0o755)
    script = (socle / "bin" / "site-deploy").read_text()
    for old, new in (
        ('SOCLE_ROOT="/home/deploy/socle"', f'SOCLE_ROOT="{srv}"'),
        ('CADDY_ROOT="/etc/caddy"', f'CADDY_ROOT="{srv / "caddy"}"'),
        ('GITHUB="https://github.com"', f'GITHUB="file://{tmp / "github"}"'),
    ):
        assert old in script, old
        script = script.replace(old, new)
    (fake / "site-deploy").write_text(script)
    return srv


def site_remote(tmp: Path, repo: str, files: dict[str, str]) -> Path:
    """Dépôt « GitHub » d'un site, avec un premier commit sur main."""
    remote = tmp / "github" / f"{repo}.git"
    remote.mkdir(parents=True)
    git(remote, "init", "-q", "-b", "main")
    git(remote, "config", "user.email", "t@example.com")
    git(remote, "config", "user.name", "T")
    commit(remote, files)
    return remote


def commit(remote: Path, files: dict[str, str], branch: str = "main") -> str:
    git(remote, "checkout", "-q", "-B", branch)
    for rel, text in files.items():
        (remote / rel).write_text(text)
    git(remote, "add", "-A")
    git(remote, "commit", "-q", "-m", "travail", "--allow-empty")
    sha = git(remote, "rev-parse", "HEAD")
    git(remote, "checkout", "-q", "main")
    return sha


def run_entry(
    srv: Path, args: list[str], command: str, stdin: str = TOKEN + "\n"
) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PATH": f"{srv / 'bin'}:{os.environ['PATH']}"}
    env["SSH_ORIGINAL_COMMAND"] = command
    return subprocess.run(
        ["bash", str(srv / "bin" / "site-deploy"), *args],
        input=stdin, capture_output=True, text=True, env=env, check=False,
    )  # fmt: skip


def calls(srv: Path) -> str:
    log = srv / "bin" / "calls.log"
    return log.read_text() if log.exists() else ""


def caddy_files(srv: Path) -> dict[str, str]:
    return {p.name: p.read_text() for p in (srv / "caddy" / "sites").glob("*.caddy")}


# --- socle-apply (v2, tickets 12 et 16) ------------------------------------------------------

KEY_SOCLE = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAISocleSocleSocleSocleSocleSocleSocleSocle0 socle"
FAKE_APPLY_DOCKER = """#!/usr/bin/env bash
# Note chaque appel. Un « caddy validate » échoue si le dossier monté contient INVALIDE.
here="$(dirname "$0")"
echo "docker $*" >> "$here/calls.log"
[ "$1 $2" = "network inspect" ] && exit 1  # serveur neuf : pas encore de réseau web
case " $* " in *" validate "*) ;; *) exit 0;; esac
prev=""
for a in "$@"; do
  if [ "$prev" = "-v" ]; then ! grep -rq INVALIDE "${a%%:*}" || exit 1; fi
  prev="$a"
done
"""


def make_apply(tmp: Path, sites: str, files: dict[str, str] | None = None) -> dict[str, Path]:
    """Dépôt socle « GitHub », HOME du serveur et socle-apply réglé sur eux."""
    from factory.cli import main  # import tardif : conftest charge factory

    socle = tmp / "socle-src"
    socle.mkdir()
    assert main(["init", "--socle", "--repo", "owner/socle", "--project", str(socle)]) == 0
    (socle / "sites.yml").write_text(sites)
    for rel, text in (files or {}).items():
        (socle / rel).write_text(text)
    remote = tmp / "github" / "socle.git"
    remote.parent.mkdir(exist_ok=True)
    shutil.copytree(socle, remote)
    git(remote, "init", "-q", "-b", "main")
    git(remote, "config", "user.email", "t@example.com")
    git(remote, "config", "user.name", "T")
    git(remote, "add", "-A")
    git(remote, "commit", "-q", "-m", "socle")
    home = tmp / "home"
    (home / ".ssh").mkdir(parents=True)
    (home / ".ssh" / "authorized_keys").write_text("ancienne\n")
    (home / "socle" / "caddy" / "sites").mkdir(parents=True)
    (home / "socle" / "caddy" / "Caddyfile").write_text("ancien\n")
    (home / "socle" / "caddy" / "sites" / "blog.caddy").write_text("journal.x {\n}\n")
    (home / "socle" / ".env").write_text("SITES_DOMAIN=ancien\n")
    fake = tmp / "fakebin"
    fake.mkdir()
    for name, text in {"docker": FAKE_APPLY_DOCKER, "flock": "#!/bin/sh\nexit 0\n"}.items():
        (fake / name).write_text(text)
        (fake / name).chmod(0o755)
    script = (socle / "bin" / "socle-apply").read_text()
    old = 'REPO_URL="https://github.com/owner/socle.git"'
    assert old in script
    (fake / "socle-apply").write_text(script.replace(old, f'REPO_URL="file://{remote}"'))
    return {"remote": remote, "home": home, "fake": fake}


def run_apply(env: dict[str, Path]) -> subprocess.CompletedProcess[str]:
    sha = git(env["remote"], "rev-parse", "main")
    full = {**os.environ, "HOME": str(env["home"]), "SSH_ORIGINAL_COMMAND": sha}
    full["PATH"] = f"{env['fake']}:{os.environ['PATH']}"
    return subprocess.run(
        ["bash", str(env["fake"] / "socle-apply")],
        input="t" * 30 + "\n", capture_output=True, text=True, env=full, check=False,
    )  # fmt: skip


def docker_calls(env: dict[str, Path]) -> str:
    log = env["fake"] / "calls.log"
    return log.read_text() if log.exists() else ""
