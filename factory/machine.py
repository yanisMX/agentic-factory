"""Machine à états des tickets : logique pure, sans entrée-sortie."""

from __future__ import annotations

from dataclasses import dataclass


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
    raise NotImplementedError


def transition(state: Progress, event: Event) -> Progress:
    raise NotImplementedError
