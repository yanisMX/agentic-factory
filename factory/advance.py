"""advance : seul chemin de transition d'un ticket (garde-fou, commit, statut)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

from factory import gitops
from factory.guards import GuardContext, check
from factory.machine import AttemptFailed, GuardPassed, agent_for, transition
from factory.next_step import feature_dir
from factory.snapshot import DEFAULT_FACTORY_ROOT
from factory.state import load_state, save_state, status_for
from factory.tickets import load_tickets, set_status

# Phases dont advance sait sortir, et le nom de la phase inscrit dans le commit.
_COMMIT_PHASE = {"code": "green", "ready": "red", "tests-fix": "tests-fix"}
_TITLE = {"green": "implémentation", "red": "tests nouveaux", "tests-fix": "correction des tests"}


@dataclass(frozen=True)
class AdvanceResult:
    ok: bool
    phase: str
    reasons: list[str] = field(default_factory=list)
    commit: str | None = None
    summary: str = ""


def advance(
    project: Path, feature: str, ticket: str, factory_root: Path | None = None
) -> AdvanceResult:
    fdir = feature_dir(project, feature)
    tickets = {t.num: t for t in load_tickets(fdir)}
    state = load_state(fdir, list(tickets.values()))
    if ticket not in state.tickets:
        return AdvanceResult(False, "?", [f"ticket {ticket} inconnu dans {feature}"])
    record = state.tickets[ticket]
    progress = record.progress
    t = tickets[ticket]

    expected = status_for(progress.phase)
    if t.status != expected:
        return AdvanceResult(
            False,
            progress.phase,
            [
                f"Status du ticket « {t.status} » incohérent avec la phase « {progress.phase} » "
                f"(attendu « {expected} ») : statut modifié hors d'advance"
            ],
        )
    agent = agent_for(progress.phase)
    label = _COMMIT_PHASE.get(progress.phase)
    if agent is None or label is None:
        return AdvanceResult(
            False, progress.phase, [f"advance ne gère pas la phase {progress.phase!r}"]
        )

    ctx = GuardContext(project, feature, ticket, agent, factory_root or DEFAULT_FACTORY_ROOT)
    verdict = check(agent, ctx)

    if not verdict.ok:
        new = transition(progress, AttemptFailed())
        state.tickets[ticket] = replace(record, progress=new)
        paths = [_rel(project, save_state(fdir, state))]
        if status_for(new.phase) != t.status:
            set_status(t.path, status_for(new.phase))
            paths.append(_rel(project, t.path))
        phase_label = "blocked" if new.phase == "blocked" else f"attempt-{new.attempts}"
        message = _message(
            ticket, phase_label, f"passage de {agent} refusé", "\n".join(verdict.reasons), agent
        )
        sha = gitops.commit_paths(project, message, paths)
        return AdvanceResult(False, new.phase, verdict.reasons, sha, message.splitlines()[0])

    new = transition(progress, GuardPassed())
    state.tickets[ticket] = replace(record, progress=new)
    save_state(fdir, state)
    set_status(t.path, status_for(new.phase))
    body = f"Garde-fou de {agent} validé."
    title = _TITLE[label]
    if label == "tests-fix":
        done = sum(
            1 for _, ph in gitops.factory_commits(project, ticket) if ph.startswith("tests-fix")
        )
        label = f"tests-fix-{done + 1}"
    message = _message(ticket, label, title, body, agent)
    sha = gitops.commit_all(project, message)
    return AdvanceResult(True, new.phase, [], sha, message.splitlines()[0])


def _rel(project: Path, path: Path) -> str:
    return str(path.relative_to(project))


def _message(ticket: str, phase: str, title: str, body: str, agent: str) -> str:
    return (
        f"factory({ticket}): {phase} — {title}\n\n{body}\n\n"
        f"Factory-Agent: {agent}\nFactory-Ticket: {ticket}\nFactory-Phase: {phase}\n"
    )
