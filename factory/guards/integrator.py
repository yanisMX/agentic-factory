"""Intégrateur : documentation seulement, et make check vert."""

from __future__ import annotations

from factory import gitops, runner
from factory.guards import GuardContext, Verdict


def check_integrator(ctx: GuardContext) -> Verdict:
    reasons = []
    touched = [
        p
        for p in gitops.changed_paths(ctx.project)
        if not (p.startswith("docs/") or p.endswith(".md"))
    ]
    if touched:
        reasons.append(
            f"l'intégrateur ne modifie que la documentation ; modifié : {', '.join(touched)}"
        )
    check = runner.run(ctx.project, "make", "check")
    if check.returncode != 0:
        tail = " | ".join(check.output.strip().splitlines()[-5:])
        reasons.append(f"make check est rouge : {tail}")
    return Verdict(not reasons, reasons)
