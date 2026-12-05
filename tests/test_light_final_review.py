"""Ticket 51 — profil light : une seule revue finale remplace les trois phases de fin."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.machine import next_feature_phase
from factory.next_step import Step, next_step

ROOT = Path(__file__).resolve().parent.parent
FEATURE = Path("docs/features/demo")
CLEAN = "# Revue finale\n\nStatus: clean\n\n## Standards et spec\n- [minor] [style] nom\n"
BLOCKING = (
    "# Revue finale\n\nStatus: blocking\n\n## Standards et spec\n- [blocking] [spec] critère 2\n"
)


def test_machine_light() -> None:
    assert next_feature_phase("final-review", True, light=True) == "done"
    assert next_feature_phase("final-review", False, light=True) == "needs-ticket"
    assert next_feature_phase("final-security", True) == "acceptance"


@pytest.fixture
def project(make_project: ProjectFactory) -> Path:
    project = make_project(T("01", status="done"))
    (project / FEATURE / "spec.md").write_text("# Spec\n\nProfile: light\n")
    (project / "Makefile").write_text("check:\n\t@true\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "travail")
    return project


def step_of(project: Path, factory: Path) -> Step:
    step = next_step(project, "demo", factory_root=factory)
    assert isinstance(step, Step), step
    return step


def review(project: Path, name: str, text: str) -> None:
    path = project / FEATURE / "reviews" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def feature_phase(project: Path) -> object:
    return json.loads((project / FEATURE / "state.json").read_text()).get("feature_phase")


def test_next_lance_la_revue_finale(project: Path, fake_factory: Path) -> None:
    step = step_of(project, fake_factory)
    assert (step.ticket, step.phase, step.agent) == ("final", "final-review", "factory-reviewer")


def test_revue_propre_termine_la_fonctionnalite(project: Path, fake_factory: Path) -> None:
    step_of(project, fake_factory)
    review(project, "final-review.md", CLEAN)
    result = advance(project, "demo", "final", factory_root=fake_factory)
    assert result.ok, result.reasons
    assert result.phase == "done" and feature_phase(project) == "done"
    assert git(project, "log", "-1", "--format=%s").startswith("factory(final): final-review-1")


def test_revue_bloquante_demande_un_ticket_puis_relance(project: Path, fake_factory: Path) -> None:
    step_of(project, fake_factory)
    review(project, "final-review.md", BLOCKING)
    result = advance(project, "demo", "final", factory_root=fake_factory)
    assert result.ok and result.phase == "needs-ticket", result.reasons
    # v2, ticket 05 : advance a écrit le ticket de correction 02 ; on le simule construit.
    (ticket,) = (project / FEATURE / "tickets").glob("02-*.md")
    ticket.write_text(ticket.read_text().replace("Status: ready", "Status: done"))
    state = json.loads((project / FEATURE / "state.json").read_text())
    state["tickets"]["02"] = {"phase": "done", "security_boundary": False}
    (project / FEATURE / "state.json").write_text(json.dumps(state))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "ticket 02 construit")
    step = step_of(project, fake_factory)
    assert step.phase == "final-review"
    review(project, "final-review-2.md", CLEAN)
    result = advance(project, "demo", "final", factory_root=fake_factory)
    assert result.ok and result.phase == "done", result.reasons


def test_le_reviewer_decrit_la_revue_finale() -> None:
    text = (ROOT / "agents/factory-reviewer.md").read_text(encoding="utf-8")
    assert "final-review" in text and "acceptance criteri" in text
