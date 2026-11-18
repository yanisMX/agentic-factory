"""Ticket 28 — les commits d'un ticket sont cherchés dans sa fonctionnalité.

Cas de kanban-agent : deux fonctionnalités ont chacune un ticket 01 dans le même
historique ; la seconde ne doit voir ni le commit rouge ni les reviews de la première.
"""

from __future__ import annotations

import json
from pathlib import Path

from conftest import ProjectFactory, T, git, write_ticket

from factory.advance import advance
from factory.next_step import Step, next_step

DEMO = Path("docs/features/demo")
OTHER = Path("docs/features/autre")
CLEAN = "# Review\n\nStatus: clean\n"


def _commit(project: Path, ticket: str, phase: str, feature: str | None) -> str:
    trailers = f"Factory-Agent: factory-reviewer\nFactory-Ticket: {ticket}\nFactory-Phase: {phase}"
    if feature is not None:
        trailers += f"\nFactory-Feature: {feature}"
    git(project, "add", "-A")
    git(project, "commit", "-q", "--allow-empty", "-m", f"factory({ticket}): {phase}\n\n{trailers}")
    return git(project, "rev-parse", "HEAD")


def _with_other_feature(project: Path) -> None:
    write_ticket(project / OTHER, T("01", status="done"))
    (project / OTHER / "spec.md").write_text("# Spec\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "autre fonctionnalité")


def _in_review(project: Path) -> None:
    (project / "Makefile").write_text("check:\n\t@true\n")
    (project / DEMO / "reviews").mkdir()
    state = {"feature": "demo", "tickets": {"01": {"phase": "review"}}}
    (project / DEMO / "state.json").write_text(json.dumps(state))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "demo en review")


def test_advance_commits_carry_the_feature(
    make_project: ProjectFactory, fake_factory: Path
) -> None:
    project = make_project(T("01", status="in-progress"))
    _in_review(project)
    next_step(project, "demo", factory_root=fake_factory)
    (project / DEMO / "reviews" / "01-1.md").write_text(CLEAN)
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons
    assert "Factory-Feature: demo" in git(project, "log", "-1", "--format=%B")


def test_next_ignores_the_red_commit_of_another_feature(
    make_project: ProjectFactory, fake_factory: Path
) -> None:
    project = make_project(T("01"))
    _with_other_feature(project)
    _commit(project, "01", "red", "autre")
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step)
    assert step.red_commit is None, f"commit rouge d'une autre fonctionnalité : {step.red_commit}"


def test_first_review_ignores_reviews_of_another_feature(
    make_project: ProjectFactory, fake_factory: Path
) -> None:
    project = make_project(T("01", status="in-progress"))
    _with_other_feature(project)
    _commit(project, "01", "review-1", "autre")
    _commit(project, "01", "review-2", "autre")
    _in_review(project)
    next_step(project, "demo", factory_root=fake_factory)
    (project / DEMO / "reviews" / "01-1.md").write_text(CLEAN)
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, f"01-1.md refusé : {result.reasons}"
    assert git(project, "log", "-1", "--format=%s").startswith("factory(01): review-1")


def test_old_commits_without_feature_are_attributed_by_their_state_file(
    make_project: ProjectFactory, fake_factory: Path
) -> None:
    # Anciens commits sans Factory-Feature : chacun a modifié le state.json de sa fonctionnalité.
    project = make_project(T("01", status="in-progress"))
    _with_other_feature(project)
    (project / OTHER / "state.json").write_text('{"feature": "autre"}')
    _commit(project, "01", "review-1", None)
    _in_review(project)
    (project / DEMO / "state.json").write_text(
        json.dumps({"feature": "demo", "tickets": {"01": {"phase": "review", "x": 1}}})
    )
    _commit(project, "01", "review-1", None)
    next_step(project, "demo", factory_root=fake_factory)
    (project / DEMO / "reviews" / "01-2.md").write_text(CLEAN)
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, f"01-2.md refusé : {result.reasons}"
    assert git(project, "log", "-1", "--format=%s").startswith("factory(01): review-2")
