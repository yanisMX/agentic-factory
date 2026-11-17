"""Seul module qui lance git."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path


class GitError(Exception):
    """Une commande git a échoué."""


def git(project: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=project, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise GitError(f"git {' '.join(args)} : {result.stderr.strip()}")
    return result.stdout.strip()


def git_dir(project: Path) -> Path:
    return Path(git(project, "rev-parse", "--absolute-git-dir"))


def is_repo(path: Path) -> bool:
    try:
        git(path, "rev-parse", "--git-dir")
    except (GitError, FileNotFoundError, NotADirectoryError):
        return False
    return True


def head(project: Path) -> str:
    return git(project, "rev-parse", "HEAD")


def branch(project: Path) -> str:
    try:
        return git(project, "symbolic-ref", "--short", "HEAD")
    except GitError:
        return "(HEAD détachée)"


def stash_fingerprint(project: Path) -> str:
    return _sha(git(project, "stash", "list", "--format=%H"))


def changed_paths(project: Path) -> list[str]:
    """Chemins modifiés, ajoutés, supprimés ou non suivis par rapport à HEAD (hors ignorés)."""
    raw = subprocess.run(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    entries = raw.split("\0")
    paths: list[str] = []
    i = 0
    while i < len(entries):
        entry = entries[i]
        if not entry:
            i += 1
            continue
        status, path = entry[:2], entry[3:]
        paths.append(path)
        if "R" in status or "C" in status:
            i += 1  # chemin d'origine du renommage ou de la copie
        i += 1
    return paths


def show_head(project: Path, path: str) -> str | None:
    try:
        return git(project, "show", f"HEAD:{path}")
    except GitError:
        return None


def meta_fingerprint(project: Path) -> str:
    """Empreinte de la configuration locale et des hooks Git du dépôt."""
    gdir = git_dir(project)
    parts = [(gdir / "config").read_text(errors="replace")]
    hooks = gdir / "hooks"
    if hooks.is_dir():
        for hook in sorted(hooks.iterdir()):
            if hook.is_file():
                parts.append(f"{hook.name}\n{hook.read_text(errors='replace')}")
    return _sha("\n--\n".join(parts))


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
