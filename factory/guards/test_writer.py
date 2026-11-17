"""Test writer : lint vert, tests et squelettes seulement, nouveaux tests rouges."""

from __future__ import annotations

from factory.guards import GuardContext, Verdict


def check_test_writer(ctx: GuardContext, phase: str) -> Verdict:
    raise NotImplementedError
