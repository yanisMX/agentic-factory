"""Faux serveur pour les tests du socle (v2, tickets 10 et 11).

Les scripts posés tournent sur des dossiers temporaires : un dépôt git local tient lieu de
GitHub, et de faux `docker`, `caddy`, `curl` et `flock` (absent de macOS) remplacent le serveur.
"""

from __future__ import annotations

import os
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
