"""Garde-fous : une règle par agent, même verdict via la CLI, le hook et advance."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

READ_ONLY_AGENTS = ("factory-reviewer", "factory-security-reviewer", "factory-acceptance-tester")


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


def combine(*verdicts: Verdict) -> Verdict:
    reasons = [r for v in verdicts for r in v.reasons]
    return Verdict(ok=all(v.ok for v in verdicts), reasons=reasons)


def check(agent: str, ctx: GuardContext) -> Verdict:
    from factory.guards.common import check_common
    from factory.guards.read_only import check_read_only
    from factory.guards.software_engineer import check_software_engineer

    common = check_common(ctx)
    if agent in READ_ONLY_AGENTS:
        return combine(common, check_read_only(ctx))
    if agent == "factory-software-engineer":
        return combine(common, check_software_engineer(ctx))
    return common
