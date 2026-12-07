"""Mise en ligne d'un site (v2, ticket 11) : dépôt GitHub privé, clé de déploiement, public.

Le passage en public se fait ici, en local, avec les droits de l'utilisateur : aucun jeton
d'administration du dépôt ne vit sur GitHub. Il n'a lieu qu'après un scan gitleaks vert de
tout l'historique, journal compris ; sinon le dépôt reste privé et le journal le dit.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from factory import gitops, journal, runner, vault

_REPO = re.compile(r"^[A-Za-z0-9_-][A-Za-z0-9_.-]*/([a-z][a-z0-9-]{0,40})$")
_HOST = re.compile(r"^[A-Za-z0-9_.-]+@[A-Za-z0-9.:-]+$")
# Serveur par défaut des sites : l'hôte dans config.toml, ses clés publiques à côté.
_SERVER_KEY = "server"
_SERVER_KNOWN_HOSTS = "server_known_hosts"
_SOCLE_KEY = "socle"  # dépôt git du socle : son sites.yml reçoit le bloc de chaque site


class PublishError(Exception):
    """Mise en ligne refusée."""


@dataclass(frozen=True)
class Setup:
    repo: str
    sites_block: str
    socle: str | None = None  # commit du socle qui inscrit le site
    socle_error: str | None = None  # inscription tentée et refusée : le bloc reste à poser


def record_deployment(project: Path, feature: str) -> str:
    """Note le déploiement au journal, seulement si le dernier Deploy de main a réussi sur HEAD."""
    sha = gitops.head(project)
    result = runner.run(
        project, "gh", "run", "list", "--workflow", "Deploy", "--branch", "main",
        "--limit", "1", "--json", "conclusion,headSha,status",
    )  # fmt: skip
    if result.returncode != 0:
        raise PublishError(f"gh run list en échec : {result.output.strip()[-300:]}")
    try:
        runs = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise PublishError("réponse de gh illisible") from exc
    last = runs[0] if isinstance(runs, list) and runs and isinstance(runs[0], dict) else {}
    if last.get("headSha") != sha or last.get("conclusion") != "success":
        raise PublishError(
            f"aucun Deploy réussi pour {sha[:7]} (dernier : {str(last.get('headSha') or '?')[:7]}, "
            f"{last.get('conclusion') or last.get('status') or 'aucun'})"
        )
    journal.append(
        project, f"{feature}/-", "-", f"{journal.DEPLOYMENT}{sha[:7]} en production", "en ligne"
    )
    return f"déploiement de {sha[:7]} noté au journal"


def visibility(project: Path, feature: str) -> str:
    spec = project / "docs" / "features" / feature / "spec.md"
    text = spec.read_text(encoding="utf-8") if spec.exists() else ""
    match = re.search(r"^Visibility:\s*(\S+)\s*$", text, re.M)
    value = match.group(1).lower() if match else "private"
    if value not in ("public", "private"):
        raise PublishError(f"Visibility « {value} » inconnue : public ou private")
    return value


def _host_in_history(project: Path) -> bool:
    """Vrai si l'adresse du serveur enregistré figure dans l'historique (fichier ou message)."""
    saved = vault.config_value(_SERVER_KEY)
    if not saved:
        return False
    address = saved.split("@", 1)[-1]
    for search in (("-S", address), ("--fixed-strings", f"--grep={address}")):
        found = runner.run(project, "git", "log", "--all", "--format=%H", *search)
        if found.stdout.strip():
            return True
    return False


def publish(project: Path, feature: str) -> str:
    """Passe le dépôt en public si la spec le demande et que le scan est vert."""
    if visibility(project, feature) == "private":
        return "Visibility: private : le dépôt reste privé"
    where = f"{feature}/-"
    if _host_in_history(project):
        journal.append(
            project, where, "publish",
            "publish refusé : l'hôte du serveur enregistré est dans l'historique, "
            "le dépôt reste privé", "privé",
        )  # fmt: skip
        raise PublishError(
            "l'hôte du serveur enregistré (factory site server) est dans l'historique : "
            "le dépôt reste privé. Le retirer de tout l'historique, puis relancer."
        )
    config = (
        [f"--config={project / '.gitleaks.toml'}"] if (project / ".gitleaks.toml").exists() else []
    )
    scans = [
        ("gitleaks", "git", "--no-banner", "--redact", "--log-opts=--all", *config, "."),
        ("gitleaks", "dir", "--no-banner", "--redact", *config, journal.JOURNAL),
    ]
    for scan in scans:
        if scan[-1] == journal.JOURNAL and not (project / journal.JOURNAL).exists():
            continue
        if runner.run(project, *scan).returncode != 0:
            journal.append(
                project, where, "publish",
                "publish refusé : gitleaks a trouvé un secret, le dépôt reste privé", "privé",
            )  # fmt: skip
            raise PublishError(
                "gitleaks a trouvé un secret : le dépôt reste privé. Lancer gitleaks en local, "
                "retirer le secret de tout l'historique et révoquer la clé."
            )
    edit = runner.run(
        project, "gh", "repo", "edit", "--visibility", "public",
        "--accept-visibility-change-consequences",
    )  # fmt: skip
    if edit.returncode != 0:
        journal.append(project, where, "publish", "publish refusé : gh repo edit en échec", "privé")
        raise PublishError(f"gh repo edit en échec : {edit.output.strip()[-300:]}")
    journal.append(
        project, where, "publish", "dépôt passé en public (scan gitleaks vert)", "public"
    )
    return "dépôt passé en public : scan gitleaks vert sur tout l'historique"


def save_server(host: str, known_hosts: Path, socle: str | None = None) -> Path:
    """Enregistre le serveur par défaut des sites : hôte et copie de ses clés publiques."""
    if not _HOST.match(host):
        raise PublishError(f"hôte « {host} » invalide : deploy@<serveur>")
    if not known_hosts.is_file():
        raise PublishError(f"{known_hosts} introuvable (sortie de ssh-keyscan <serveur>)")
    copy = vault.config_dir() / _SERVER_KNOWN_HOSTS
    copy.parent.mkdir(parents=True, exist_ok=True)
    copy.write_text(known_hosts.read_text(encoding="utf-8"), encoding="utf-8")
    vault.set_config(_SERVER_KEY, host)
    if socle:
        vault.set_config(_SOCLE_KEY, socle)
    return copy


def _with_block(sites: str, name: str, block: str) -> str:
    """sites.yml avec le bloc du site, à la place de l'ancien s'il y en avait un."""
    kept: list[str] = []
    skipping = False
    for line in sites.splitlines(keepends=True):
        if line.startswith("  - name: "):
            skipping = line.strip() == f"- name: {name}"
        if not skipping:
            kept.append(line)
    text = "".join(kept)
    return (text if text.endswith("\n") else text + "\n") + block


def _inscribe(name: str, block: str) -> str | None:
    """Inscrit le site dans sites.yml du socle enregistré et pousse ; rend le commit."""
    socle = vault.config_value(_SOCLE_KEY)
    if socle is None:
        return None
    with tempfile.TemporaryDirectory(prefix="factory-socle-") as tmp:
        work = Path(tmp) / "socle"

        def git(*args: str, cwd: Path = work) -> str:
            result = runner.run(cwd, "git", *args)
            if result.returncode != 0:
                raise PublishError(
                    f"socle : git {args[0]} en échec : {result.output.strip()[-300:]}"
                )
            return result.stdout.strip()

        git("clone", "-q", socle, str(work), cwd=Path(tmp))
        sites = work / "sites.yml"
        if not sites.is_file():
            raise PublishError(f"socle : sites.yml absent de {socle}")
        sites.write_text(_with_block(sites.read_text(encoding="utf-8"), name, block), "utf-8")
        git("add", "sites.yml")
        git("commit", "-q", "-m", f"sites : ajout de {name}")
        git("push", "-q", "origin", "HEAD")
        return git("rev-parse", "--short", "HEAD")


def _server(host: str | None, known_hosts: Path | None) -> tuple[str, Path]:
    """L'hôte et les clés donnés, sinon ceux du serveur enregistré."""
    saved = vault.config_value(_SERVER_KEY)
    host = host or saved
    if known_hosts is None and saved:
        known_hosts = vault.config_dir() / _SERVER_KNOWN_HOSTS
    if host is None or known_hosts is None:
        raise PublishError(
            "aucun serveur : passe --host et --known-hosts, ou enregistre-le une fois avec "
            "factory site server --host deploy@<serveur> --known-hosts <fichier>"
        )
    return host, known_hosts


def setup(
    project: Path,
    repo: str,
    host: str | None = None,
    known_hosts: Path | None = None,
    keep_key: Path | None = None,
) -> Setup:
    """Crée le dépôt privé, sa clé de déploiement et ses secrets ; rend le bloc de sites.yml."""
    match = _REPO.match(repo)
    if match is None:
        raise PublishError(f"dépôt « {repo} » invalide : propriétaire/nom-du-site (minuscules)")
    name = match.group(1)
    host, known_hosts = _server(host, known_hosts)
    if not _HOST.match(host):
        raise PublishError(f"hôte « {host} » invalide : deploy@<serveur>")
    if keep_key is not None and keep_key.resolve().is_relative_to(project.resolve()):
        raise PublishError("--keep-key doit pointer hors du projet : une clé ne se commite jamais")
    if not known_hosts.is_file():
        raise PublishError(f"{known_hosts} introuvable (sortie de ssh-keyscan <serveur>)")

    def gh(*args: str, stdin: str | None = None) -> None:
        result = runner.run(project, "gh", *args, stdin=stdin)
        if result.returncode != 0:
            raise PublishError(f"gh {args[0]} {args[1]} en échec : {result.output.strip()[-300:]}")

    gh("repo", "create", repo, "--private", "--source", str(project), "--remote", "origin")
    # La clé privée ne quitte ce dossier temporaire que vers les secrets du dépôt.
    with tempfile.TemporaryDirectory(prefix="factory-deploy-key-") as tmp:
        key = Path(tmp) / "deploy_key"
        made = runner.run(
            project, "ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", f"{name}-deploy",
            "-f", str(key),
        )  # fmt: skip
        if made.returncode != 0:
            raise PublishError(f"ssh-keygen en échec : {made.output.strip()[-300:]}")
        gh("secret", "set", "DEPLOY_SSH_KEY", "--repo", repo, stdin=key.read_text())
        public = key.with_suffix(".pub").read_text().strip()
        if keep_key is not None:  # pour verify-site-key.sh, à supprimer ensuite
            # Créée en 0600 d'emblée : aucun instant où un autre utilisateur la lirait.
            fd = os.open(keep_key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(key.read_text(encoding="utf-8"))
    gh("secret", "set", "DEPLOY_HOST", "--repo", repo, stdin=host)
    gh("secret", "set", "DEPLOY_KNOWN_HOSTS", "--repo", repo, stdin=known_hosts.read_text())
    block = f"  - name: {name}\n    subdomain: {name}\n    repo: {repo}\n    deploy_key: {public}\n"
    journal.append(project, "-/-", "-", f"site setup : dépôt privé {repo} et clé créés", "-")
    try:
        inscribed = _inscribe(name, block)
    except PublishError as exc:
        journal.append(
            project, "-/-", "-", f"site setup : inscription au socle refusée ({exc})", "-"
        )
        return Setup(repo, block, socle_error=str(exc))
    if inscribed:
        journal.append(project, "-/-", "-", f"site setup : inscrit au socle ({inscribed})", "-")
    return Setup(repo, block, socle=inscribed)
