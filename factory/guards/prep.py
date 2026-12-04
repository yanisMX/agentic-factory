"""Ticket de préparation : pas de test modifié, et make check vert."""

from __future__ import annotations

from factory import gitops, runner
from factory.guards import GuardContext, Verdict
from factory.testdiff import is_test_path


def check_prep(ctx: GuardContext) -> Verdict:
    reasons = [
        f"{p} : un ticket de préparation ne modifie pas les tests"
        for p in gitops.changed_paths(ctx.project)
        if is_test_path(p)
    ]
    check = runner.run(ctx.project, "make", "check")
    if check.returncode != 0:
        tail = " | ".join(check.output.strip().splitlines()[-5:])
        reasons.append(f"make check est rouge : {tail}")
    return Verdict(not reasons, reasons)
