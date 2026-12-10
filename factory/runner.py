"""Seul module, avec gitops, qui lance des processus (make, pytest)."""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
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


def _kill_group(process: subprocess.Popen[str]) -> None:
    """TERM au groupe de processus, KILL après 10 s ; rien ne survit à l'appel."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=10)
    except (ProcessLookupError, PermissionError, subprocess.TimeoutExpired):
        pass
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, signal.SIGKILL)  # petits-enfants qui ignorent TERM
    process.wait()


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

    env est complet : rien n'est hérité du parent. SIGTERM ou SIGINT reçu pendant le passage
    tue le groupe, puis sort (menace C13). La sortie standard va ligne par ligne dans log_path.
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    process = subprocess.Popen(
        list(argv),
        cwd=project,
        env=dict(env),
        stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        start_new_session=True,
    )
    interrupted: list[int] = []
    previous: dict[signal.Signals, object] = {}
    if threading.current_thread() is threading.main_thread():
        for sig in (signal.SIGTERM, signal.SIGINT):
            previous[sig] = signal.signal(sig, lambda n, _f: interrupted.append(n))

    def feed() -> None:
        assert process.stdin is not None and stdin is not None
        try:
            process.stdin.write(stdin)
            process.stdin.close()
        except OSError:  # la CLI a fermé son entrée avant de tout lire
            pass

    drain_error: list[OSError] = []

    def drain() -> None:
        assert process.stdout is not None
        try:
            log_path.unlink(missing_ok=True)  # jamais d'écriture à travers un lien posé par l'agent
            fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except OSError as exc:  # lien reposé entre `unlink` et `open` : on tue la CLI, on le dit
            drain_error.append(exc)
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(process.pid, signal.SIGKILL)
            return
        with os.fdopen(fd, "w", encoding="utf-8") as log:
            for line in process.stdout:
                log.write(line)
                log.flush()
                if on_line is not None:
                    on_line(line)

    threads = [threading.Thread(target=drain, daemon=True)]
    if stdin is not None:
        threads.append(threading.Thread(target=feed, daemon=True))
    for thread in threads:
        thread.start()
    timed_out = False
    try:
        while process.poll() is None and not interrupted:
            if time.monotonic() - started >= timeout_s:
                timed_out = True
                break
            time.sleep(0.05)
        if process.poll() is None:
            _kill_group(process)
        else:  # la CLI a fini : un petit-fils resté en vie est tué avec le groupe
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(process.pid, signal.SIGKILL)
        for thread in threads:
            thread.join(timeout=10)
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)  # type: ignore[arg-type]
    if interrupted:
        raise SystemExit(128 + interrupted[0])
    if drain_error:
        raise OSError(f"journal {log_path} illisible ou remplacé : {drain_error[0]}")
    return BoundedRun(
        process.returncode, timed_out, int((time.monotonic() - started) * 1000), log_path
    )
