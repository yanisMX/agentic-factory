"""Ticket 25 — numéro du fichier de review indépendant du compteur de blocages."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.next_step import next_step

FEATURE = Path("docs/features/demo")
CLEAN = "# Review\n\nStatus: clean\n"


def test_review_apres_une_review_propre_et_une_securite_bloquante(
    make_project: ProjectFactory, fake_factory: Path
) -> None:
    # Cas du projet d'essai : review-1 propre, security-1 bloquante, retour en review.
    project = make_project(T("01", status="in-progress", security="yes"))
    (project / "Makefile").write_text("check:\n\t@true\n")
    reviews = project / FEATURE / "reviews"
    reviews.mkdir()
    (reviews / "01-1.md").write_text(CLEAN)
    (reviews / "01-security-1.md").write_text(
        "# Sécurité\n\nStatus: blocking\n\n## Sécurité\n- [blocking] [bypass] fuite\n"
    )
    state = {
        "feature": "demo",
        "tickets": {
            "01": {
                "phase": "review",
                "security_boundary": True,
                "review_cycles": 0,
                "security_cycles": 1,
            }
        },
    }
    (project / FEATURE / "state.json").write_text(json.dumps(state))
    git(project, "add", "-A")
    for phase in ("review-1", "security-1"):
        git(
            project,
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            f"factory(01): {phase}\n\nFactory-Agent: factory-reviewer\nFactory-Ticket: 01\n"
            f"Factory-Phase: {phase}",
        )
    next_step(project, "demo", factory_root=fake_factory)
    (reviews / "01-2.md").write_text(CLEAN)
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons
    assert git(project, "log", "-1", "--format=%s").startswith("factory(01): review-2")
    assert (reviews / "01-1.md").read_text() == CLEAN
