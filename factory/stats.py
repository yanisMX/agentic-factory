"""Statistiques des défauts bloquants relevés par les reviews."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Stats:
    by_category: dict[str, int] = field(default_factory=dict)
    by_ticket: dict[str, int] = field(default_factory=dict)


def blocking_defects(project: Path, feature: str) -> Stats:
    raise NotImplementedError
