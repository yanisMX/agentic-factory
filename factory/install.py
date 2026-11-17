"""Installation de l'usine dans ~/.claude : liens élément par élément, sauvegarde, lanceur."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


class InstallRefused(Exception):
    """Installation refusée (cible protégée ou vrai dossier personnel en test)."""


@dataclass(frozen=True)
class Action:
    kind: str
    target: Path
    source: Path | None = None


@dataclass(frozen=True)
class InstallReport:
    actions: list[Action] = field(default_factory=list)


def install(
    home: Path,
    repo: Path | None = None,
    dry_run: bool = False,
    now: datetime | None = None,
    python: str | None = None,
) -> InstallReport:
    raise NotImplementedError
