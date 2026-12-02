"""Garde-fous : une règle par agent, même verdict via la CLI, le hook et advance."""

from __future__ import annotations

import fcntl
import hashlib
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

FINAL = "final"  # pseudo-ticket des phases de fin de fonctionnalité
DEVELOPER = "factory-developer"
TEST_PHASES = ("ready", "tests-fix")  # étape « tests » du développeur ; « code » = implémentation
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


def build_context(
    project: Path, feature: str, ticket: str, agent: str, factory_root: Path
) -> GuardContext:
    """Contexte d'un passage, avec le fichier que l'agent de review a le droit d'écrire."""
    from factory.reviews import expected_review
    from factory.state import load_state
    from factory.tickets import load_tickets

    allowed: tuple[str, ...] = ()
    fdir = project / "docs" / "features" / feature
    if ticket == FINAL and (fdir / "tickets").is_dir():
        from factory.reviews import expected_feature_file
        from factory.state import effective_feature_phase

        state = load_state(fdir, load_tickets(fdir))
        path = expected_feature_file(project, feature, effective_feature_phase(state), state)
        if path is not None:
            allowed = (str(path.relative_to(project)),)
    elif (fdir / "tickets").is_dir():
        record = load_state(fdir, load_tickets(fdir)).tickets.get(ticket)
        if record is not None:
            review = expected_review(project, feature, ticket, record.progress)
            if review is not None:
                allowed = (str(review.relative_to(project)),)
    return GuardContext(project, feature, ticket, agent, factory_root, allowed)


def combine(*verdicts: Verdict) -> Verdict:
    reasons = [r for v in verdicts for r in v.reasons]
    return Verdict(ok=all(v.ok for v in verdicts), reasons=reasons)


@contextmanager
def project_lock(project: Path) -> Iterator[None]:
    """Un garde à la fois par projet (ticket 47) : le hook Stop, `guard` et `advance`
    lanceraient sinon deux `make check` en parallèle (verrou de build de Vite)."""
    key = hashlib.sha256(str(project.resolve()).encode()).hexdigest()[:16]
    path = Path(tempfile.gettempdir()) / f"factory-guard-{key}.lock"
    with path.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def check(agent: str, ctx: GuardContext) -> Verdict:
    with project_lock(ctx.project):
        return _check(agent, ctx)


def _check(agent: str, ctx: GuardContext) -> Verdict:
    from factory.guards.common import check_common
    from factory.guards.read_only import check_read_only

    common = check_common(ctx)
    if agent in READ_ONLY_AGENTS:
        return combine(common, check_read_only(ctx))
    if agent == DEVELOPER:
        return combine(common, _check_developer(ctx, current_phase(ctx)))
    if agent == "factory-architect":
        from factory.guards.architect import check_architect

        return combine(common, check_architect(ctx, ticket_kind(ctx)))
    if agent == "factory-integrator":
        from factory.guards.integrator import check_integrator

        return combine(common, check_integrator(ctx))
    return common


def _check_developer(ctx: GuardContext, phase: str) -> Verdict:
    """Un seul agent, deux étapes : la règle appliquée dépend de la phase du ticket."""
    from factory.guards.software_engineer import check_software_engineer
    from factory.guards.test_writer import check_test_writer

    if phase in TEST_PHASES:
        return check_test_writer(ctx, phase)
    if phase == "code":
        return check_software_engineer(ctx)
    return Verdict(False, [f"{DEVELOPER} n'a rien à faire en phase {phase!r}"])


def current_phase(ctx: GuardContext) -> str:
    from factory.state import load_state
    from factory.tickets import load_tickets

    fdir = ctx.project / "docs" / "features" / ctx.feature
    record = load_state(fdir, load_tickets(fdir)).tickets.get(ctx.ticket)
    return record.progress.phase if record else "?"


def ticket_kind(ctx: GuardContext) -> str:
    from factory.tickets import load_tickets

    fdir = ctx.project / "docs" / "features" / ctx.feature
    if not (fdir / "tickets").is_dir():
        return "feature"
    found = [t for t in load_tickets(fdir) if t.num == ctx.ticket]
    return found[0].kind if found else "feature"
