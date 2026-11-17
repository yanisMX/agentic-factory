"""Étape suivante d'une fonctionnalité et brief de l'agent."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Step:
    agent: str
    ticket: str
    phase: str
    read: list[str]
    red_commit: str | None
    then: str


@dataclass(frozen=True)
class Stop:
    reason: str


def next_step(project: Path, feature: str) -> Step | Stop:
    raise NotImplementedError
