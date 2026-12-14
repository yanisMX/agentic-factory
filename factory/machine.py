"""Machine à états des tickets : logique pure, sans entrée-sortie."""

from __future__ import annotations

from dataclasses import dataclass, replace

MAX_CYCLES = 3  # le 3e cycle bloquant bloque le ticket : 2 corrections au plus
MAX_ATTEMPTS = 3

_AGENTS = {
    "ready": "factory-developer",
    "tests-fix": "factory-developer",
    "code": "factory-developer",
    "review": "factory-reviewer",
    "security-review": "factory-security-reviewer",
}
_REVIEW_KIND = {"review": "review", "security-review": "security"}


class InvalidTransition(Exception):
    """Événement impossible dans la phase courante."""


@dataclass(frozen=True)
class Progress:
    phase: str
    security_boundary: bool = False
    review_cycles: int = 0
    security_cycles: int = 0
    attempts: int = 0
    blocked_reason: str | None = None
    blocked_from: str | None = None  # phase reprise par factory unblock
    light: bool = False  # profil light de la fonctionnalité (ticket 50)


@dataclass(frozen=True)
class GuardPassed:
    """Le garde-fou de l'agent de la phase a accepté le passage."""


@dataclass(frozen=True)
class AttemptFailed:
    """Un passage d'agent n'a pas abouti (garde-fou refusé ou résultat partiel)."""


@dataclass(frozen=True)
class ReviewRead:
    kind: str
    verdict: str
    targets_tests: bool


Event = GuardPassed | AttemptFailed | ReviewRead


def agent_for(phase: str) -> str | None:
    """Agent chargé d'une phase active, ou None si la phase n'appelle aucun agent."""
    return _AGENTS.get(phase)


def transition(state: Progress, event: Event) -> Progress:
    if state.phase not in _AGENTS:
        raise InvalidTransition(f"aucune transition depuis la phase {state.phase!r}")
    if isinstance(event, AttemptFailed):
        return _attempt_failed(state)
    if isinstance(event, GuardPassed):
        return _guard_passed(state)
    return _review_read(state, event)


def _attempt_failed(state: Progress) -> Progress:
    attempts = state.attempts + 1
    if attempts >= MAX_ATTEMPTS:
        return replace(
            state,
            phase="blocked",
            attempts=attempts,
            blocked_reason="attempts",
            blocked_from=state.phase,
        )
    return replace(state, attempts=attempts)


def _guard_passed(state: Progress) -> Progress:
    if state.phase in ("ready", "tests-fix"):
        return replace(state, phase="code", attempts=0)
    if state.phase == "code":
        if not state.light:
            return replace(state, phase="review", attempts=0)
        phase = "security-review" if state.security_boundary else "done"
        return replace(state, phase=phase, attempts=0)
    raise InvalidTransition(f"un garde-fou ne fait pas sortir de la phase {state.phase!r}")


def _review_read(state: Progress, event: ReviewRead) -> Progress:
    expected = _REVIEW_KIND.get(state.phase)
    if expected is None or event.kind != expected:
        raise InvalidTransition(f"review {event.kind!r} inattendue en phase {state.phase!r}")
    if event.verdict == "clean":
        if event.kind == "review" and state.security_boundary:
            return replace(state, phase="security-review", attempts=0)
        return replace(state, phase="done", attempts=0)
    if event.verdict != "blocking":
        raise InvalidTransition(f"verdict inconnu : {event.verdict!r}")
    field = "review_cycles" if event.kind == "review" else "security_cycles"
    cycles = getattr(state, field) + 1
    phase = "tests-fix" if event.targets_tests else "code"
    if cycles >= MAX_CYCLES:
        return replace(
            state,
            phase="blocked",
            blocked_reason=field,
            blocked_from=phase,
            attempts=0,
            **{field: cycles},
        )
    return replace(state, phase=phase, attempts=0, **{field: cycles})


FEATURE_AGENTS = {
    "final-security": "factory-security-reviewer",
    "acceptance": "factory-acceptance-tester",
    "integration": "factory-integrator",
    "final-review": "factory-reviewer",  # profil light (ticket 51)
}
# Profil light : une seule revue finale remplace sécurité finale, acceptation et intégration.
LIGHT_FEATURE_PHASES = ["final-review", "done"]


def next_feature_phase(phase: str, accepted: bool, light: bool = False) -> str:
    """Phase de fonctionnalité suivante : verdict accepté, ou attente d'un nouveau ticket."""
    if not accepted:
        return "needs-ticket"
    order = (
        LIGHT_FEATURE_PHASES if light else ["final-security", "acceptance", "integration", "done"]
    )
    if phase not in order[:-1]:
        raise InvalidTransition(f"aucune transition de fonctionnalité depuis {phase!r}")
    return order[order.index(phase) + 1]


ARCHITECT = "factory-architect"

# Rôles de la table des rôles (roles-multi-outils) : source unique pour roles, delegate et cli.
ROLES: tuple[str, ...] = (
    "architect",
    "developer",
    "reviewer",
    "security-reviewer",
    "acceptance-tester",
    "integrator",
)
READ_ONLY_ROLES: tuple[str, ...] = ("reviewer", "security-reviewer", "acceptance-tester")


def role_of(agent: str) -> str:
    """Rôle d'un agent : "factory-developer" → "developer"."""
    return agent.removeprefix("factory-")


ARCHITECT_KINDS = ("docs", "prep")  # tickets sans cycle rouge → vert, menés par l'architecte


def architect_transition(state: Progress, event: Event) -> Progress:
    """Ticket de documentation ou de préparation : un seul passage, puis done."""
    if state.phase != "ready":
        raise InvalidTransition(f"aucune transition depuis la phase {state.phase!r}")
    if isinstance(event, AttemptFailed):
        return _attempt_failed(state)
    if isinstance(event, GuardPassed):
        return replace(state, phase="done", attempts=0)
    raise InvalidTransition("pas de review pour un ticket de l'architecte")
