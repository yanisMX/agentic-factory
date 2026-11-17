"""Garde-fous : une règle par agent, même verdict via la CLI, le hook et advance."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Verdict:
    ok: bool
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class GuardContext:
    project: Path
    feature: str
    ticket: str
    agent: str
    factory_root: Path
    allowed_paths: tuple[str, ...] = ()


def check(agent: str, ctx: GuardContext) -> Verdict:
    raise NotImplementedError
