"""État mécanique d'une fonctionnalité (state.json), écrit uniquement par advance."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from factory.machine import Progress
from factory.tickets import Ticket, feature_profile

STATE_FILE = "state.json"

# Phase initiale d'un ticket absent de state.json, selon son statut.
_INITIAL_PHASE = {
    "draft": "draft",
    "ready": "ready",
    "done": "done",
    "blocked": "blocked",
    "abandoned": "abandoned",
}
CLOSED = ("done", "abandoned")  # phases qui ferment un ticket


class StateError(Exception):
    """État de fonctionnalité incohérent."""


@dataclass(frozen=True)
class TicketRecord:
    progress: Progress
    red_commit: str | None = None
    last_commit: str | None = None
    stash_fingerprint: str | None = None


@dataclass
class FeatureState:
    feature: str
    light: bool = False  # profil light (ticket 50) : lu dans spec.md, jamais stocké
    tickets: dict[str, TicketRecord] = field(default_factory=dict)
    feature_phase: str | None = None
    final_cycles: int = 0
    qa_cycles: int = 0
    integration_cycles: int = 0
    tickets_at_block: int | None = None
    mockup_done: bool = False  # phase maquette d'un site (v2, ticket 07)


def _record(raw: dict[str, object], ticket: Ticket, light: bool) -> TicketRecord:
    def num(key: str) -> int:
        value = raw.get(key, 0)
        return value if isinstance(value, int) else 0

    def text(key: str) -> str | None:
        value = raw.get(key)
        return value if isinstance(value, str) else None

    progress = Progress(
        phase=str(raw["phase"]),
        security_boundary=bool(raw.get("security_boundary", ticket.security_boundary)),
        review_cycles=num("review_cycles"),
        security_cycles=num("security_cycles"),
        attempts=num("attempts"),
        blocked_reason=text("blocked_reason"),
        blocked_from=text("blocked_from"),
        light=light,
    )
    return TicketRecord(
        progress, text("red_commit"), text("last_commit"), text("stash_fingerprint")
    )


def load_state(feature_dir: Path, tickets: list[Ticket]) -> FeatureState:
    """État persistant, complété en mémoire pour les tickets que advance n'a pas encore vus."""
    path = feature_dir / STATE_FILE
    raw: dict[str, object] = json.loads(path.read_text()) if path.exists() else {}
    stored = raw.get("tickets", {})
    stored_tickets: dict[str, dict[str, object]] = stored if isinstance(stored, dict) else {}
    state = FeatureState(feature=feature_dir.name, light=feature_profile(feature_dir) == "light")
    phase = raw.get("feature_phase")
    state.feature_phase = phase if isinstance(phase, str) else None
    for key in ("final_cycles", "qa_cycles", "integration_cycles"):
        value = raw.get(key, 0)
        setattr(state, key, value if isinstance(value, int) else 0)
    state.mockup_done = raw.get("mockup") == "done"
    at_block = raw.get("tickets_at_block")
    state.tickets_at_block = at_block if isinstance(at_block, int) else None
    for ticket in tickets:
        stored_phase = stored_tickets.get(ticket.num, {}).get("phase")
        if ticket.num in stored_tickets and not (stored_phase == "draft" != ticket.status):
            # un ticket draft passé en ready par l'utilisateur suit son statut (ticket 07)
            state.tickets[ticket.num] = _record(stored_tickets[ticket.num], ticket, state.light)
            continue
        initial = _INITIAL_PHASE.get(ticket.status)
        if initial is None:
            allowed = ", ".join(_INITIAL_PHASE)
            raise StateError(
                f"{ticket.path} : statut « {ticket.status} » inconnu pour un ticket "
                f"sans état (statuts permis : {allowed})"
            )
        state.tickets[ticket.num] = TicketRecord(
            Progress(initial, ticket.security_boundary, light=state.light)
        )
    return state


def status_for(phase: str) -> str:
    """Statut lisible du ticket correspondant à une phase."""
    return phase if phase in ("draft", "ready", "done", "blocked", "abandoned") else "in-progress"


def save_state(feature_dir: Path, state: FeatureState) -> Path:
    tickets: dict[str, dict[str, object]] = {}
    for num, rec in sorted(state.tickets.items()):
        p = rec.progress
        entry: dict[str, object] = {
            "phase": p.phase,
            "security_boundary": p.security_boundary,
            "review_cycles": p.review_cycles,
            "security_cycles": p.security_cycles,
            "attempts": p.attempts,
        }
        if p.blocked_reason:
            entry["blocked_reason"] = p.blocked_reason
        if p.blocked_from:
            entry["blocked_from"] = p.blocked_from
        if rec.red_commit:
            entry["red_commit"] = rec.red_commit
        tickets[num] = entry
    data: dict[str, object] = {"feature": state.feature}
    if state.feature_phase:
        data["feature_phase"] = state.feature_phase
    if state.mockup_done:
        data["mockup"] = "done"
    if state.final_cycles:
        data["final_cycles"] = state.final_cycles
    if state.qa_cycles:
        data["qa_cycles"] = state.qa_cycles
    if state.integration_cycles:
        data["integration_cycles"] = state.integration_cycles
    if state.tickets_at_block is not None:
        data["tickets_at_block"] = state.tickets_at_block
    data["tickets"] = tickets
    path = feature_dir / STATE_FILE
    path.write_text(json.dumps(data, indent=2) + "\n")
    return path


def effective_feature_phase(state: FeatureState) -> str:
    """Phase de fonctionnalité, une fois tous les tickets terminés.

    Après un arrêt « nouveau ticket », la sécurité finale reprend dès qu'un
    ticket a été ajouté (et terminé, puisque l'appelant l'exige).
    """
    first = "final-review" if state.light else "final-security"
    phase = state.feature_phase or first
    if (
        phase == "needs-ticket"
        and state.tickets_at_block is not None
        and len(state.tickets) > state.tickets_at_block
    ):
        return first
    return phase
