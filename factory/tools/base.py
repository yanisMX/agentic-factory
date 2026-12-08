"""Interface commune des adaptateurs d'outil, pure (contenu au ticket 05).

Module à part : les adaptateurs importent ces types sans importer factory.tools,
qui les indexe (sinon import circulaire).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from factory.roles import RoleSetting


@dataclass(frozen=True)
class PassSpec:
    """Ce qu'il faut lancer, sans détail d'outil."""

    project: str
    feature: str
    ticket: str
    role: str
    setting: RoleSetting
    read_only: bool
    prompt: str
    resume_id: str | None  # None = conversation neuve
    session_id: str | None  # identifiant choisi d'avance (Claude Code seul)
    scratch_dir: str  # écrivable par un rôle en lecture seule
    last_message_path: str  # fichier de -o (Codex)
    hook_command: str  # lanceur factory-hook, pour pre-bash


@dataclass(frozen=True)
class Invocation:
    argv: tuple[str, ...]
    stdin: str | None
    env_set: Mapping[str, str]  # FACTORY_TOOL, FACTORY_MODEL, FACTORY_DELEGATE
    env_drop: tuple[str, ...]  # motifs de variables à retirer


@dataclass(frozen=True)
class ToolEvent:
    """Événement du flux d'une CLI, réutilisable par Studio."""

    kind: str  # text | tool_call | tool_result | usage | conversation | end | quota | error
    text: str = ""
    data: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class PassOutcome:
    status: str  # ok | quota | error
    report: str | None
    conversation_id: str | None
    tokens: int | None  # None = inconnu, jamais 0 par défaut
    reset_at: str | None  # ISO 8601 UTC, si l'outil la donne
    detail: str  # une ligne, sans contenu du modèle


@dataclass(frozen=True)
class HookReply:
    code: int
    stdout: str
    stderr: str


class ToolAdapter(Protocol):
    name: str

    def invocation(self, spec: PassSpec) -> Invocation: ...

    def events(self, line: str) -> list[ToolEvent]: ...  # une ligne du flux

    def outcome(
        self, events: Sequence[ToolEvent], returncode: int, last_message: str | None
    ) -> PassOutcome: ...

    def quota_probe(self) -> tuple[str, ...] | None: ...  # agy : ("agy", "usage", "--json")

    def reset_from_probe(self, stdout: str, model: str | None) -> str | None: ...

    def hook_command(self, payload: Mapping[str, object]) -> str | None: ...

    def hook_reply(self, reasons: Sequence[str]) -> HookReply: ...

    def valid_conversation_id(self, value: str) -> bool: ...
