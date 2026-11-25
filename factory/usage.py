"""Usage d'un passage, rattaché après coup par une note Git."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class UsageResult:
    ok: bool
    message: str


def record_usage(
    project: Path, feature: str, ticket: str, tokens: int | None, duration_ms: int | None
) -> UsageResult:
    raise NotImplementedError
