"""Décision humaine sur un ticket bloqué : factory unblock et factory abandon.

`unblock` écrit la décision dans `decisions/NN-k.md`, que le brief de l'agent lit, et
remet le ticket dans la phase d'avant le blocage, avec un seul cycle de plus.
`abandon` ferme le ticket sans le livrer : la fonctionnalité continue sans lui.
Les deux commitent l'état, le ticket, la décision et le journal.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from factory import gitops, journal
from factory.machine import MAX_CYCLES
from factory.next_step import feature_dir
from factory.state import CLOSED, load_state, save_state, status_for
from factory.tickets import load_tickets, set_status

DECISIONS = "decisions"


def _rel(project: Path, path: Path) -> str:
    return str(path.relative_to(project))


def unblock(project: Path, feature: str, ticket: str, decision: str) -> str | None:
    """Débloque le ticket ; rend la raison d'un refus, ou None."""
    if not decision.strip():
        return "décision vide : écris ce que l'agent doit faire"
    fdir = feature_dir(project, feature)
    tickets = {t.num: t for t in load_tickets(fdir)}
    state = load_state(fdir, list(tickets.values()))
    record = state.tickets.get(ticket)
    if record is None:
        return f"ticket inconnu : {ticket}"
    progress = record.progress
    if progress.phase != "blocked":
        return f"ticket {ticket} en phase {progress.phase} : seul un ticket bloqué se débloque"
    reason = progress.blocked_reason
    new = replace(
        progress,
        phase=progress.blocked_from or "code",
        attempts=0,
        blocked_reason=None,
        blocked_from=None,
        review_cycles=MAX_CYCLES - 1 if reason == "review_cycles" else progress.review_cycles,
        security_cycles=MAX_CYCLES - 1 if reason == "security_cycles" else progress.security_cycles,
    )
    state.tickets[ticket] = replace(record, progress=new)
    folder = fdir / DECISIONS
    folder.mkdir(exist_ok=True)
    index = len(list(folder.glob(f"{ticket}-*.md"))) + 1
    note = folder / f"{ticket}-{index}.md"
    note.write_text(
        f"# Décision {index} sur le ticket {ticket}\n\n"
        f"Prise par l'utilisateur après le blocage ({progress.blocked_reason}). "
        f"Elle prime sur les reviews précédentes.\n\n{decision.strip()}\n",
        encoding="utf-8",
    )
    t = tickets[ticket]
    set_status(t.path, status_for(new.phase))
    paths = [
        _rel(project, save_state(fdir, state)),
        _rel(project, t.path),
        _rel(project, note),
        _rel(project, journal.append(
            project, f"{feature}/{ticket}", "blocked",
            f"décision de l'utilisateur ({note.name}), reprise en {new.phase}", new.phase,
        )),
    ]  # fmt: skip
    gitops.commit_paths(
        project, f"factory({ticket}): décision {index}\n\n{decision.strip()}", paths
    )
    return None


def abandon(project: Path, feature: str, ticket: str, reason: str) -> str | None:
    """Abandonne le ticket ; rend la raison d'un refus, ou None."""
    if not reason.strip():
        return "raison vide : dis pourquoi le ticket est abandonné"
    fdir = feature_dir(project, feature)
    tickets = {t.num: t for t in load_tickets(fdir)}
    state = load_state(fdir, list(tickets.values()))
    record = state.tickets.get(ticket)
    if record is None:
        return f"ticket inconnu : {ticket}"
    if record.progress.phase in CLOSED:
        return f"ticket {ticket} déjà fermé ({record.progress.phase})"
    waiting = sorted(
        num
        for num, t in tickets.items()
        if ticket in t.blocked_by and state.tickets[num].progress.phase not in CLOSED
    )
    if waiting:
        return (
            f"ticket {ticket} attendu par {', '.join(waiting)} : "
            "abandonne-les d'abord, ou retire la dépendance"
        )
    new = replace(record.progress, phase="abandoned", blocked_reason=None, blocked_from=None)
    state.tickets[ticket] = replace(record, progress=new)
    t = tickets[ticket]
    set_status(t.path, status_for(new.phase))
    paths = [
        _rel(project, save_state(fdir, state)),
        _rel(project, t.path),
        _rel(project, journal.append(
            project, f"{feature}/{ticket}", record.progress.phase,
            f"abandon décidé par l'utilisateur : {reason.strip()}", "abandoned",
        )),
    ]  # fmt: skip
    gitops.commit_paths(project, f"factory({ticket}): abandon\n\n{reason.strip()}", paths)
    return None
