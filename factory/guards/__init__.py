"""Garde-fous : une règle par agent, même verdict via la CLI, le hook et advance."""

from __future__ import annotations

import fcntl
import hashlib
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from factory.machine import READ_ONLY_ROLES

FINAL = "final"  # pseudo-ticket des phases de fin de fonctionnalité
DEVELOPER = "factory-developer"
TEST_PHASES = ("ready", "tests-fix")  # étape « tests » du développeur ; « code » = implémentation
READ_ONLY_AGENTS = tuple(f"factory-{role}" for role in READ_ONLY_ROLES)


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
    """Verdict de l'agent. Un verdict accepté sur la même empreinte est réutilisé
    (ticket 48) : le hook Stop et `advance` ne lancent plus deux `make check`."""
    with project_lock(ctx.project):
        key = _fingerprint(agent, ctx)
        store = _verdict_store(ctx.project)
        if key is not None and store.is_file() and store.read_text() == key:
            return Verdict(True)
        verdict = _check(agent, ctx)
        if verdict.ok and key is not None:
            store.write_text(key)
        else:
            store.unlink(missing_ok=True)
        return verdict


def _verdict_store(project: Path) -> Path:
    key = hashlib.sha256(str(project.resolve()).encode()).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / f"factory-verdict-{key}.txt"


def _tree_state(root: Path) -> str:
    """HEAD et contenu des fichiers modifiés ou non suivis (hors ignorés)."""
    from factory import gitops

    parts = [gitops.head(root)]
    for path in sorted(gitops.changed_paths(root)):
        target = root / path
        data = target.read_bytes() if target.is_file() else b"<absent>"
        parts.append(f"{path}\0{hashlib.sha256(data).hexdigest()}")
    return "\n".join(parts)


def _fingerprint(agent: str, ctx: GuardContext) -> str | None:
    """Empreinte de ce que le garde juge ; None si elle ne peut pas être calculée."""
    try:
        state = "\n--\n".join(
            [
                agent,
                ctx.feature,
                ctx.ticket,
                _tree_state(ctx.project),
                _tree_state(ctx.factory_root),
            ]
        )
    except Exception:  # noqa: BLE001 — sans empreinte, on ne réutilise rien
        return None
    return hashlib.sha256(state.encode()).hexdigest()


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
