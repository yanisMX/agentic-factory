"""advance : seul chemin de transition d'un ticket (garde-fou, commit, statut)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class AdvanceResult:
    ok: bool
    phase: str
    reasons: list[str] = field(default_factory=list)
    commit: str | None = None


def advance(
    project: Path, feature: str, ticket: str, factory_root: Path | None = None
) -> AdvanceResult:
    raise NotImplementedError
