"""Étape suivante d'une fonctionnalité et brief de l'agent."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from factory import journal, mockup, snapshot
from factory.gitops import git_dir, latest_red
from factory.machine import ARCHITECT, ARCHITECT_KINDS, FEATURE_AGENTS, agent_for
from factory.state import CLOSED, effective_feature_phase, load_state
from factory.tickets import Ticket, load_tickets

_IN_FLIGHT = ("tests-fix", "code", "review", "security-review")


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


def feature_dir(project: Path, feature: str) -> Path:
    return project / "docs" / "features" / feature


def plan_step(project: Path, feature: str) -> Step | Stop:
    """Lit l'étape suivante sans l'enregistrer (ni instantané, ni journal, ni current.json)."""
    fdir = feature_dir(project, feature)
    if not fdir.is_dir():
        return Stop(f"fonctionnalité introuvable : {fdir}")
    tickets = load_tickets(fdir)
    state = load_state(fdir, tickets)
    if mockup.is_site(fdir):
        gate = _mockup_gate(project, fdir, feature, state.mockup_done, tickets)
        if gate is not None:
            return gate
    phases = {num: rec.progress.phase for num, rec in state.tickets.items()}

    blocked = [num for num, phase in phases.items() if phase == "blocked"]
    if blocked:
        return Stop(
            f"ticket(s) bloqué(s) : {', '.join(blocked)} — décision humaine requise "
            f'(factory unblock {feature} <ticket> "<décision>", '
            f'ou factory abandon {feature} <ticket> "<raison>")'
        )

    by_num = {t.num: t for t in tickets}
    chosen = next((n for n, ph in phases.items() if ph in _IN_FLIGHT), None)
    if chosen is None:
        chosen = next(
            (
                t.num
                for t in tickets
                if phases[t.num] == "ready" and all(phases.get(b) == "done" for b in t.blocked_by)
            ),
            None,
        )
    if chosen is None:
        if all(phase in CLOSED for phase in phases.values()):
            return _feature_step(project, fdir, feature, effective_feature_phase(state))
        return Stop("aucun ticket disponible : dépendances non terminées ou tickets en draft")

    phase = phases[chosen]
    agent = agent_for(phase)
    if by_num[chosen].kind in ARCHITECT_KINDS and phase == "ready":
        agent, phase = ARCHITECT, by_num[chosen].kind
    assert agent is not None  # phases choisies : toutes actives
    step = Step(
        agent=agent,
        ticket=chosen,
        phase=phase,
        read=_brief(project, fdir, by_num[chosen].path, chosen),
        red_commit=state.tickets[chosen].red_commit or latest_red(project, feature, chosen),
        then=f"factory advance {feature} {chosen}",
    )
    return step


def next_step(project: Path, feature: str, factory_root: Path | None = None) -> Step | Stop:
    """L'étape suivante, enregistrée : current.json, journal et instantané."""
    step = plan_step(project, feature)
    _record_validation(project, feature)
    if isinstance(step, Stop):
        return step
    _write_current(project, feature, step)
    what = "maquette" if step.ticket == mockup.MOCKUP else f"lancer {step.agent}"
    journal.append(project, f"{feature}/{step.ticket}", step.phase, f"next : {what}", "en cours")
    snapshot.take(
        project, feature, step.ticket, step.agent, factory_root or snapshot.DEFAULT_FACTORY_ROOT
    )
    return step


def _record_validation(project: Path, feature: str) -> None:
    """Le « oui » de l'utilisateur : début de la mesure jusqu'au déploiement (ticket 15)."""
    fdir = feature_dir(project, feature)
    if not fdir.is_dir() or not mockup.is_site(fdir) or journal.has_validation(project, feature):
        return
    tickets = load_tickets(fdir)
    if not load_state(fdir, tickets).mockup_done:
        return
    if mockup.direction_problem(fdir) or mockup.validation_problem(fdir, tickets):
        return
    journal.append(
        project, f"{feature}/{mockup.MOCKUP}", "ready",
        f"{journal.VALIDATION}spec, maquette et tickets", "ouverts",
    )  # fmt: skip


def _mockup_gate(
    project: Path,
    fdir: Path,
    feature: str,
    done: bool,
    tickets: list[Ticket],
) -> Step | Stop | None:
    """Direction visuelle, puis maquette, puis validation : avant tout ticket d'un site."""
    problem = mockup.direction_problem(fdir)
    if problem is not None:
        return Stop(problem)
    if done:
        waiting = mockup.validation_problem(fdir, tickets)
        if waiting is not None:
            return Stop(waiting)
        return None
    names = ("spec.md", "design.md")
    step = Step(
        agent=mockup.DEVELOPER,
        ticket=mockup.MOCKUP,
        phase=mockup.MOCKUP,
        read=[str((fdir / n).relative_to(project)) for n in names if (fdir / n).exists()],
        red_commit=None,
        then=f"factory advance {feature} {mockup.MOCKUP}",
    )
    return step


def _feature_step(project: Path, fdir: Path, feature: str, phase: str) -> Step | Stop:
    if phase == "done":
        return Stop("fonctionnalité terminée : merge et push restent à valider par l'utilisateur")
    if phase == "blocked":
        return Stop("2e revue finale bloquante : décision humaine requise")
    if phase == "needs-ticket":
        return Stop(
            "défaut bloquant en sécurité finale ou échec d'acceptation : "
            "ajouter un nouveau ticket (décision humaine)"
        )
    agent = FEATURE_AGENTS[phase]
    names = ("spec.md", "architecture.md", "design.md", "qa-report.md")
    paths = [fdir / n for n in names if (fdir / n).exists()]
    paths.extend(sorted((fdir / "reviews").glob("*.md")))
    step = Step(
        agent=agent,
        ticket="final",
        phase=phase,
        read=[str(p.relative_to(project)) for p in paths],
        red_commit=None,
        then=f"factory advance {feature} final",
    )
    return step


def _brief(project: Path, fdir: Path, ticket_path: Path, num: str) -> list[str]:
    paths = [p for p in (fdir / "spec.md", fdir / "architecture.md") if p.exists()]
    paths.append(ticket_path)
    paths.extend(sorted((fdir / "reviews").glob(f"{num}-*.md")))
    paths.extend(sorted((fdir / "decisions").glob(f"{num}-*.md")))
    return [str(p.relative_to(project)) for p in paths]


def _write_current(project: Path, feature: str, step: Step) -> None:
    target = git_dir(project) / "factory" / "current.json"
    target.parent.mkdir(exist_ok=True)
    payload = {"feature": feature, "ticket": step.ticket, "agent": step.agent}
    target.write_text(json.dumps(payload))
