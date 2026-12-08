"""Lanceurs d'un passage délégué : local (adaptateur + runner) ou courtier par socket Unix.

Seul module nouveau autorisé à importer socket. Contenu aux tickets 06 et 10.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from factory.tools import PassOutcome, PassSpec


@dataclass(frozen=True)
class LaunchResult:
    outcome: PassOutcome
    timed_out: bool
    duration_ms: int
    log_path: str | None


class Launcher(Protocol):
    def launch(self, spec: PassSpec) -> LaunchResult: ...


class LocalLauncher:
    """tools.ADAPTERS[spec.setting.tool] + runner.run_bounded ; sonde de quota."""

    def launch(self, spec: PassSpec) -> LaunchResult:
        raise NotImplementedError


class SocketLauncher:
    """Client du courtier de Studio (FACTORY_DELEGATE_SOCKET) ; jamais de repli local."""

    def __init__(self, socket_path: str) -> None:
        self.socket_path = socket_path

    def launch(self, spec: PassSpec) -> LaunchResult:
        raise NotImplementedError


def from_env(env: Mapping[str, str]) -> Launcher:
    """SocketLauncher si FACTORY_DELEGATE_SOCKET est défini, sinon LocalLauncher."""
    raise NotImplementedError
