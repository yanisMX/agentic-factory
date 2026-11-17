"""Software engineer : tout vert, et aucun test modifié depuis le commit rouge."""

from __future__ import annotations

from pathlib import PurePosixPath

from factory import gitops, runner
from factory.guards import GuardContext, Verdict

RED_PHASES = ("red", "tests-fix")


def is_test_path(path: str) -> bool:
    p = PurePosixPath(path)
    return (
        "tests" in p.parts
        or p.name == "conftest.py"
        or (p.suffix == ".py" and (p.name.startswith("test_") or p.stem.endswith("_test")))
    )


def red_reference(ctx: GuardContext) -> str | None:
    """Dernier commit rouge (ou de correction des tests) du ticket."""
    for sha, phase in gitops.factory_commits(ctx.project, ctx.ticket):
        if phase == "red" or phase.startswith("tests-fix"):
            return sha
    return None


def check_software_engineer(ctx: GuardContext) -> Verdict:
    red = red_reference(ctx)
    if red is None:
        return Verdict(False, [f"aucun commit rouge pour le ticket {ctx.ticket}"])
    reasons = []
    touched = [p for p in gitops.changed_since(ctx.project, red) if is_test_path(p)]
    if touched:
        reasons.append(f"tests modifiés depuis le commit rouge {red[:7]} : {', '.join(touched)}")
    check = runner.run(ctx.project, "make", "check")
    if check.returncode != 0:
        tail = " | ".join(check.output.strip().splitlines()[-5:])
        reasons.append(f"make check est rouge : {tail}")
    return Verdict(not reasons, reasons)
