"""factory init : gabarits de documentation et tickets du socle, sans jamais écraser."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class InitReport:
    existing_project: bool
    created: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def init(project: Path) -> InitReport:
    raise NotImplementedError
