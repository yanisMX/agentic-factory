"""Seul module, avec gitops, qui lance des processus (make, pytest)."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RunResult:
    returncode: int
    output: str
    stdout: str = ""


# La machine a peu de disque : pytest efface ses dossiers temporaires à la fin
# au lieu de garder les 3 derniers passages (ticket 45).
_NO_TMP_RETENTION = "-o tmp_path_retention_policy=none"


def _sober_env(env: Mapping[str, str] | None) -> dict[str, str]:
    # Un worker xdist (la suite de l'usine lancée par le garde-fou) ne transmet pas son
    # identité : le pytest lancé ici se croirait sinon lui-même en parallèle.
    inherited = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_XDIST_")}
    full = {**inherited, **(env or {})}
    current = full.get("PYTEST_ADDOPTS", "").strip()
    if _NO_TMP_RETENTION not in current:
        full["PYTEST_ADDOPTS"] = f"{current} {_NO_TMP_RETENTION}".strip()
    return full


def run(
    project: Path, *cmd: str, env: Mapping[str, str] | None = None, stdin: str | None = None
) -> RunResult:
    full_env = _sober_env(env)
    # Dossier temporaire privé, effacé après la commande : un pytest lancé ici nettoie
    # les anciens dossiers de pytest-of-<user> et viderait sinon celui d'un pytest parent.
    with tempfile.TemporaryDirectory(prefix="factory-run-") as tmp:
        if not env or "TMPDIR" not in env:
            full_env["TMPDIR"] = tmp
        result = subprocess.run(
            list(cmd),
            cwd=project,
            env=full_env,
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
        )
    return RunResult(result.returncode, result.stdout + result.stderr, result.stdout)


def start(project: Path, *cmd: str) -> subprocess.Popen[bytes]:
    """Lance un processus en arrière-plan (serveur de prévisualisation), sortie ignorée."""
    return subprocess.Popen(
        list(cmd),
        cwd=project,
        env=_sober_env(None),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def stop(process: subprocess.Popen[bytes]) -> None:
    """Arrête un processus lancé par start ; tué s'il ignore l'arrêt poli."""
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def pytest_command(project: Path) -> tuple[str, ...]:
    """pytest du projet : via uv s'il a un pyproject.toml, sinon l'interpréteur courant."""
    if (project / "pyproject.toml").exists():
        return ("uv", "run", "pytest")
    return (sys.executable, "-m", "pytest")


@dataclass(frozen=True)
class BoundedRun:
    returncode: int
    timed_out: bool
    duration_ms: int
    log_path: Path  # sortie standard brute, ligne par ligne


def run_bounded(
    project: Path,
    argv: Sequence[str],
    *,
    stdin: str | None,
    env: Mapping[str, str],
    timeout_s: float,
    log_path: Path,
    on_line: Callable[[str], None] | None = None,
) -> BoundedRun:
    """Lance une CLI d'outil dans son propre groupe de processus, tué entier à l'échéance.

    env est complet : rien n'est hérité du parent. Contenu au ticket 06.
    """
    raise NotImplementedError
