"""Étape « tests » du développeur : lint vert, tests et squelettes seuls, tests rouges."""

from __future__ import annotations

from factory import runner
from factory.guards import GuardContext, Verdict
from factory.skeleton import skeleton_violations
from factory.testdiff import TestRunError, classify_tests

# TestingLibraryElementError : élément attendu introuvable (tests du front, ticket 41).
ALLOWED_RED = ("AssertionError", "NotImplementedError", "TestingLibraryElementError")


def check_test_writer(ctx: GuardContext, phase: str) -> Verdict:
    reasons: list[str] = []
    lint = runner.run(ctx.project, "make", "lint")
    if lint.returncode != 0:
        tail = " | ".join(lint.output.strip().splitlines()[-5:])
        reasons.append(f"make lint est rouge : {tail}")
    reasons.extend(skeleton_violations(ctx.project, ctx.feature, "HEAD"))
    try:
        delta = classify_tests(ctx.project, "HEAD", runner.pytest_command(ctx.project))
    except TestRunError as exc:
        return Verdict(False, [*reasons, str(exc)])

    if phase == "tests-fix":
        # Ticket 46 : un helper ou un faux corrigé dans le fichier rend rouges des tests
        # au corps inchangé, pour la bonne raison. L'étape code devra les remettre au vert.
        for nodeid in sorted(delta.unchanged):
            result = delta.results[nodeid]
            if (
                nodeid.split("::", 1)[0] in delta.touched_files
                and result.outcome == "failed"
                and result.exc_type in ALLOWED_RED
            ):
                delta.unchanged.discard(nodeid)
                delta.new_or_changed.add(nodeid)
    if not delta.new_or_changed:
        reasons.append("aucun test nouveau ou modifié : un passage rouge doit en écrire")
    for nodeid in sorted(delta.new_or_changed):
        result = delta.results[nodeid]
        if result.outcome == "passed":
            if not result.green_ok_reason:
                reasons.append(
                    f"{nodeid} : nouveau test déjà vert, sans marqueur factory_green_ok justifié"
                )
        elif result.outcome == "skipped":
            reasons.append(f"{nodeid} : nouveau test ignoré (skip)")
        elif result.exc_type not in ALLOWED_RED:
            reasons.append(
                f"{nodeid} : échoue sur {result.exc_type or 'une erreur inconnue'} "
                "(attendu : AssertionError, NotImplementedError ou TestingLibraryElementError)"
            )
    for nodeid in sorted(delta.unchanged):
        result = delta.results[nodeid]
        if result.outcome in ("failed", "error"):
            reasons.append(f"{nodeid} : test existant cassé ({result.exc_type})")
    reasons.extend(
        f"{n} : marqueur factory_green_ok sans raison" for n in delta.unjustified_markers
    )
    if phase == "ready":
        reasons.extend(f"{n} : test existant supprimé" for n in sorted(delta.removed))
    return Verdict(not reasons, reasons)
