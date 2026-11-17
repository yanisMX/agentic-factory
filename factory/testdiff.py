"""Nouveaux tests ou modifiés, tests inchangés, et issue de chacun."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PYTEST = ("uv", "run", "pytest")


@dataclass(frozen=True)
class Outcome:
    outcome: str
    exc_type: str | None = None
    green_ok: bool = False
    green_ok_reason: str | None = None


@dataclass(frozen=True)
class TestDelta:
    __test__ = False  # pas une classe de tests pour pytest

    new_or_changed: set[str] = field(default_factory=set)
    unchanged: set[str] = field(default_factory=set)
    removed: set[str] = field(default_factory=set)
    results: dict[str, Outcome] = field(default_factory=dict)
    unjustified_markers: list[str] = field(default_factory=list)


def classify_tests(
    project: Path, base_ref: str, pytest_cmd: Sequence[str] = DEFAULT_PYTEST
) -> TestDelta:
    raise NotImplementedError
