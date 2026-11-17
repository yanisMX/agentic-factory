"""Seul module qui lance git."""

from __future__ import annotations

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
