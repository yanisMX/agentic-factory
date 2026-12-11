"""Lanceurs d'un passage délégué : local (adaptateur + runner) ou courtier par socket Unix.

Seul module nouveau autorisé à importer socket. Contenu aux tickets 06 et 10.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import socket
import time
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from datetime import datetime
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
        scratch = Path(spec.scratch_dir)
        if scratch.is_symlink():  # revue finale : mkdir suivrait un lien planté
            return LaunchResult(
                PassOutcome("error", None, None, None, None, "dossier scratch : lien refusé"),
                False,
                0,
                None,
            )
        scratch.mkdir(parents=True, exist_ok=True)
        log_path = last.parent.parent / f"{last.stem}.log"
        events: list[ToolEvent] = []
        # Le flux direct fait foi : jamais le journal brut, que l'agent peut écrire (revue 05-1).
        try:
            run = run_bounded(
                project,
                invocation.argv,
                stdin=invocation.stdin,
                env=env,
                timeout_s=timeout_seconds(spec.setting),
                log_path=log_path,
                on_line=lambda line: events.extend(adapter.events(line)),
            )
        except OSError as exc:  # journal impossible à ouvrir : passage en erreur explicite
            return LaunchResult(
                PassOutcome("error", None, None, None, None, f"passage arrêté : {exc}"[:200]),
                False,
                0,
                None,
            )
        outcome = adapter.outcome(events, run.returncode, None)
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


MAX_REPORT = 1024 * 1024  # octets
SOCKET_MARGIN_S = 30.0  # marge ajoutée à la durée du passage pour le délai du socket
MAX_REPLY = 8 * 1024 * 1024  # une ligne de réponse, échappements JSON compris
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


class BrokerError(Exception):
    """Réponse du courtier absente ou mal formée."""


def spec_sha256(spec: PassSpec) -> str:
    """SHA-256 du JSON canonique du PassSpec, sans `session_id` (UUID aléatoire, non rejouable)."""
    fields = {key: value for key, value in asdict(spec).items() if key != "session_id"}
    canonical = json.dumps(fields, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _count(value: object) -> int:
    if type(value) is not int or value < 0:
        raise BrokerError("entier invalide dans la réponse")
    return value


def _opt_text(value: object, limit: int) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or len(value.encode("utf-8")) > limit:
        raise BrokerError("texte invalide dans la réponse")
    return value


def parse_reply(line: bytes, tool: str) -> LaunchResult:
    """La réponse est une donnée non fiable : types et tailles vérifiés."""
    try:
        data = json.loads(line)
    except (ValueError, RecursionError) as exc:  # un JSON très imbriqué épuise la pile
        raise BrokerError("réponse illisible") from exc
    if not isinstance(data, dict) or data.get("v") != 1:
        raise BrokerError("réponse inconnue")
    out = data.get("outcome")
    if not isinstance(out, dict) or type(data.get("timed_out")) is not bool:
        raise BrokerError("réponse incomplète")
    status = out.get("status")
    if status not in ("ok", "quota", "error"):
        raise BrokerError("statut inconnu")
    report = _opt_text(out.get("report"), MAX_REPORT)
    reset = _opt_text(out.get("reset_at"), 64)
    if reset is not None:
        try:
            datetime.fromisoformat(reset)
        except ValueError as exc:
            raise BrokerError("heure non ISO") from exc
    conv = _opt_text(out.get("conversation_id"), 200)
    if conv is not None and not tools.ADAPTERS[tool].valid_conversation_id(conv):
        raise BrokerError("identifiant de conversation invalide")
    tokens = out.get("tokens")
    detail = _opt_text(out.get("detail"), 1000) or ""
    outcome = PassOutcome(
        status,
        report,
        conv,
        None if tokens is None else _count(tokens),
        reset,
        _CONTROL.sub(" ", detail),
    )
    return LaunchResult(outcome, data["timed_out"], _count(data.get("duration_ms")), None)


class SocketLauncher:
    """Client du courtier de Studio (FACTORY_DELEGATE_SOCKET) ; jamais de repli local."""

    def __init__(self, socket_path: str) -> None:
        self.socket_path = socket_path

    def launch(self, spec: PassSpec) -> LaunchResult:
        request = {
            "v": 1,
            "project": spec.project,
            "feature": spec.feature,
            "ticket": spec.ticket,
            "tool": spec.setting.tool,
            "model": spec.setting.model,
            "spec_sha256": spec_sha256(spec),
        }
        try:
            return parse_reply(self._exchange(request, spec), spec.setting.tool)
        except (OSError, BrokerError) as exc:  # aucun repli local (C15) : une erreur = code 1
            return LaunchResult(
                PassOutcome("error", None, None, None, None, f"courtier : {exc}"[:200]),
                False,
                0,
                None,
            )

    def _exchange(self, request: dict[str, object], spec: PassSpec) -> bytes:
        if not self.socket_path:  # variable définie mais vide : refus, jamais de repli local
            raise BrokerError("chemin du socket vide")
        deadline = time.monotonic() + timeout_seconds(spec.setting) + SOCKET_MARGIN_S
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(max(deadline - time.monotonic(), 0.001))
            conn.connect(self.socket_path)
            conn.sendall(json.dumps(request).encode("utf-8") + b"\n")
            data = b""
            while not data.endswith(b"\n"):
                remaining = deadline - time.monotonic()  # échéance totale, pas par morceau
                if remaining <= 0:
                    raise BrokerError("délai dépassé")
                conn.settimeout(remaining)
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
                if len(data) > MAX_REPLY:
                    raise BrokerError("réponse trop longue")
        if not data.endswith(b"\n"):
            raise BrokerError("réponse absente ou coupée")
        return data


def from_env(env: Mapping[str, str]) -> Launcher:
    """SocketLauncher si FACTORY_DELEGATE_SOCKET est défini (même vide), sinon LocalLauncher."""
    socket_path = env.get("FACTORY_DELEGATE_SOCKET")
    return SocketLauncher(socket_path) if socket_path is not None else LocalLauncher()
