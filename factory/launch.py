"""Lanceurs d'un passage délégué : local (adaptateur + runner) ou courtier par socket Unix.

Seul module nouveau autorisé à importer socket. Contenu aux tickets 06 et 10.
"""

from __future__ import annotations

import fnmatch
import os
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol

from factory import tools
from factory.roles import RoleSetting
from factory.runner import run_bounded
from factory.tools import PassOutcome, PassSpec, ToolEvent


@dataclass(frozen=True)
class LaunchResult:
    outcome: PassOutcome
    timed_out: bool
    duration_ms: int
    log_path: str | None


class Launcher(Protocol):
    def launch(self, spec: PassSpec) -> LaunchResult: ...


def timeout_seconds(setting: RoleSetting) -> float:
    """Durée maximale du passage ; l'échelle de test n'est lue que sous FACTORY_TESTING."""
    scale = 1.0
    if os.environ.get("FACTORY_TESTING"):
        try:
            scale = float(os.environ.get("FACTORY_DELEGATE_TIMEOUT_SCALE", "1"))
        except ValueError:
            scale = 1.0
    return setting.timeout_minutes * 60 * scale


class LocalLauncher:
    """tools.ADAPTERS[spec.setting.tool] + runner.run_bounded ; sonde de quota."""

    def launch(self, spec: PassSpec) -> LaunchResult:
        adapter = tools.ADAPTERS[spec.setting.tool]
        invocation = adapter.invocation(spec)
        env = {
            key: value
            for key, value in os.environ.items()
            if not any(fnmatch.fnmatchcase(key, pattern) for pattern in invocation.env_drop)
        }
        env.update(invocation.env_set)
        project = Path(spec.project)
        last = Path(spec.last_message_path)
        last.parent.mkdir(parents=True, exist_ok=True)
        last.unlink(missing_ok=True)
        Path(spec.scratch_dir).mkdir(parents=True, exist_ok=True)
        log_path = last.parent.parent / f"{last.stem}.log"
        events: list[ToolEvent] = []
        # Le flux direct fait foi : jamais le journal brut, que l'agent peut écrire (revue 05-1).
        run = run_bounded(
            project,
            invocation.argv,
            stdin=invocation.stdin,
            env=env,
            timeout_s=timeout_seconds(spec.setting),
            log_path=log_path,
            on_line=lambda line: events.extend(adapter.events(line)),
        )
        message = last.read_text(encoding="utf-8") if last.is_file() else None
        outcome = adapter.outcome(events, run.returncode, message)
        probe = adapter.quota_probe()
        if outcome.status == "quota" and probe is not None:
            lines: list[str] = []
            run_bounded(
                project,
                probe,
                stdin=None,
                env=env,
                timeout_s=30,
                log_path=last.parent / f"{last.stem}.probe.log",
                on_line=lines.append,
            )
            reset = adapter.reset_from_probe("".join(lines), spec.setting.model)
            outcome = replace(outcome, reset_at=reset or outcome.reset_at)
        return LaunchResult(outcome, run.timed_out, run.duration_ms, str(log_path))


class SocketLauncher:
    """Client du courtier de Studio (FACTORY_DELEGATE_SOCKET) ; jamais de repli local."""

    def __init__(self, socket_path: str) -> None:
        self.socket_path = socket_path

    def launch(self, spec: PassSpec) -> LaunchResult:
        raise NotImplementedError


def from_env(env: Mapping[str, str]) -> Launcher:
    """SocketLauncher si FACTORY_DELEGATE_SOCKET est défini, sinon LocalLauncher."""
    socket_path = env.get("FACTORY_DELEGATE_SOCKET")
    return SocketLauncher(socket_path) if socket_path else LocalLauncher()
