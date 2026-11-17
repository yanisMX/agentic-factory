"""Software engineer : tout vert, et aucun test modifié depuis le commit rouge."""

from __future__ import annotations

from factory import gitops, runner
from factory.guards import GuardContext, Verdict
from factory.guards.config import config_violations
from factory.testdiff import is_test_path

RED_PHASES = ("red", "tests-fix")


def red_reference(ctx: GuardContext) -> str | None:
    """Dernier commit rouge (ou de correction des tests) du ticket."""
    return gitops.latest_red(ctx.project, ctx.ticket)


def check_software_engineer(ctx: GuardContext) -> Verdict:
    red = red_reference(ctx)
    if red is None:
        return Verdict(False, [f"aucun commit rouge pour le ticket {ctx.ticket}"])
    reasons = []
    touched = [p for p in gitops.changed_since(ctx.project, red) if is_test_path(p)]
    if touched:
        reasons.append(f"tests modifiés depuis le commit rouge {red[:7]} : {', '.join(touched)}")
    if _ticket_kind(ctx) != "tooling":
        reasons.extend(config_violations(ctx.project, red))
    check = runner.run(ctx.project, "make", "check")
    if check.returncode != 0:
        tail = " | ".join(check.output.strip().splitlines()[-5:])
        reasons.append(f"make check est rouge : {tail}")
    return Verdict(not reasons, reasons)


def _ticket_kind(ctx: GuardContext) -> str:
    from factory.tickets import load_tickets

    fdir = ctx.project / "docs" / "features" / ctx.feature
    found = [t for t in load_tickets(fdir) if t.num == ctx.ticket]
    return found[0].kind if found else "feature"
