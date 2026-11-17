"""Règles communes à tous les agents."""

from __future__ import annotations

from factory.guards import GuardContext, Verdict


def check_common(ctx: GuardContext) -> Verdict:
    raise NotImplementedError
