"""Étape « code » du développeur : tout vert, et aucun test modifié depuis le commit rouge."""

from __future__ import annotations

from factory import gitops, runner
from factory.guards import GuardContext, Verdict, ticket_kind
from factory.guards.architecture_note import architecture_note_violations
from factory.guards.config import config_violations
from factory.testdiff import is_test_path
from factory.tickets import feature_profile

RED_PHASES = ("red", "tests-fix")


def red_reference(ctx: GuardContext) -> str | None:
    """Dernier commit rouge (ou de correction des tests) du ticket."""
    return gitops.latest_red(ctx.project, ctx.feature, ctx.ticket)


def check_software_engineer(ctx: GuardContext) -> Verdict:
    red = red_reference(ctx)
    if red is None:
        return Verdict(False, [f"aucun commit rouge pour le ticket {ctx.ticket}"])
    reasons = []
    touched = [p for p in gitops.changed_since(ctx.project, red) if is_test_path(p)]
    if touched:
        reasons.append(f"tests modifiés depuis le commit rouge {red[:7]} : {', '.join(touched)}")
    if ticket_kind(ctx) != "tooling":
        reasons.extend(config_violations(ctx.project, red))
    if feature_profile(ctx.project / "docs" / "features" / ctx.feature) != "light":
        # profil light : le plan tient dans spec.md, sans architecture.md (ticket 50)
        reasons.extend(architecture_note_violations(ctx.project, ctx.feature))
    check = runner.run(ctx.project, "make", "check")
    if check.returncode != 0:
        tail = " | ".join(check.output.strip().splitlines()[-5:])
        reasons.append(f"make check est rouge : {tail}")
    return Verdict(not reasons, reasons)
