"""Conversations des passages délégués : .factory/delegate/conversations.json (ticket 07)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Conversation:
    tool: str
    conversation_id: str
    phase: str  # phase du passage qui l'a ouverte ou reprise


def should_resume(
    phase: str, last_factory_phase: str | None, stored: Conversation | None, tool: str
) -> bool:
    """Pure : reprendre seulement en phase code, après red, tests-fix-<n> ou attempt-<n>."""
    raise NotImplementedError


def load(project: Path, feature: str, ticket: str, role: str) -> Conversation | None:
    raise NotImplementedError


def save(project: Path, feature: str, ticket: str, role: str, conv: Conversation) -> None:
    raise NotImplementedError
