"""Ticket de préparation : types d'interface (ticket 17)."""

from __future__ import annotations

from factory.guards import GuardContext, Verdict


def check_prep(ctx: GuardContext) -> Verdict:
    raise NotImplementedError
