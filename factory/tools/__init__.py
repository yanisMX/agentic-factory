"""Adaptateurs purs des CLI d'outils, indexés par nom d'outil (contenu au ticket 05)."""

from __future__ import annotations

from collections.abc import Mapping

from factory.tools.agy import AgyAdapter
from factory.tools.base import (
    HookReply,
    Invocation,
    PassOutcome,
    PassSpec,
    ToolAdapter,
    ToolEvent,
)
from factory.tools.claude import ClaudeAdapter
from factory.tools.codex import CodexAdapter

__all__ = [
    "ADAPTERS",
    "EFFORTS",
    "VERSIONS",
    "HookReply",
    "Invocation",
    "PassOutcome",
    "PassSpec",
    "ToolAdapter",
    "ToolEvent",
]

ADAPTERS: Mapping[str, ToolAdapter] = {
    "claude-code": ClaudeAdapter(),
    "codex": CodexAdapter(),
    "agy": AgyAdapter(),
}

# Efforts admis par outil, lus par roles.validate (F-018).
# agy : aide et changelog ; claude-code : aide de claude 2.1 ;
# codex : chaînes du binaire 0.174 (l'aide ne liste pas les valeurs), à confirmer au ticket 05.
EFFORTS: Mapping[str, tuple[str, ...]] = {
    "claude-code": ("low", "medium", "high", "xhigh", "max"),
    "codex": ("minimal", "low", "medium", "high", "xhigh"),
    "agy": ("low", "medium", "high", "xhigh", "max"),
}

# Version vérifiée de chaque CLI : une autre version donne un avertissement au journal.
VERSIONS: Mapping[str, str] = {
    "claude-code": "2.1",
    "codex": "0.174",
    "agy": "1.5",
}
