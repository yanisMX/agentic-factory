"""Ticket de préparation : types d'interface, sans logique, dans les fichiers déclarés."""

from __future__ import annotations

from factory import gitops, runner
from factory.guards import GuardContext, Verdict
from factory.skeleton import skeleton_violations
from factory.testdiff import is_test_path


def check_prep(ctx: GuardContext) -> Verdict:
    reasons = [
        f"{p} : un ticket de préparation ne modifie pas les tests"
        for p in gitops.changed_paths(ctx.project)
        if is_test_path(p)
    ]
    reasons.extend(
        v
        for v in skeleton_violations(ctx.project, ctx.feature, "HEAD", allow_types=True)
        if not v.startswith("docs/")
    )
    check = runner.run(ctx.project, "make", "check")
    if check.returncode != 0:
        tail = " | ".join(check.output.strip().splitlines()[-5:])
        reasons.append(f"make check est rouge : {tail}")
    return Verdict(not reasons, reasons)
