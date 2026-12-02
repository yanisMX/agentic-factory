"""Ticket 50 — profil light : un ticket passe de code à done, sans review par ticket."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.machine import GuardPassed, Progress, transition
from factory.next_step import next_step
from factory.tickets import TicketFormatError, feature_profile

FEATURE = Path("docs/features/demo")


def test_light_code_mene_a_done() -> None:
    assert transition(Progress("code", light=True), GuardPassed()).phase == "done"


def test_light_frontiere_de_securite_garde_sa_review() -> None:
    state = Progress("code", security_boundary=True, light=True)
    assert transition(state, GuardPassed()).phase == "security-review"


def test_full_code_mene_a_review() -> None:
    assert transition(Progress("code"), GuardPassed()).phase == "review"


@pytest.mark.parametrize(
    ("spec", "profile"),
    [("# Spec\n\nProfile: light\n", "light"), ("# Spec\n", "full"), ("Profile: full\n", "full")],
)
def test_profil_lu_dans_la_spec(tmp_path: Path, spec: str, profile: str) -> None:
    (tmp_path / "spec.md").write_text(spec)
    assert feature_profile(tmp_path) == profile


def test_profil_inconnu_refuse(tmp_path: Path) -> None:
    (tmp_path / "spec.md").write_text("Profile: lite\n")
    with pytest.raises(TicketFormatError, match=r"lite.*light"):
        feature_profile(tmp_path)


@pytest.fixture
def light_project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    """Ticket 01 en phase code d'une fonctionnalité light, sans architecture.md."""
    project = make_project(T("01", status="in-progress"))
    (project / FEATURE / "spec.md").write_text("# Spec\n\nProfile: light\n")
    (project / FEATURE / "architecture.md").unlink()
    (project / "Makefile").write_text("check:\n\t@grep -q vert app.py\n")
    (project / "app.py").write_text("ETAT = 'rouge'\n")
    (project / "tests").mkdir()
    (project / "tests" / "test_app.py").write_text("def test_app():\n    assert False\n")
    (project / FEATURE / "state.json").write_text(
        json.dumps({"feature": "demo", "tickets": {"01": {"phase": "code"}}})
    )
    git(project, "add", "-A")
    git(
        project,
        "commit",
        "-q",
        "-m",
        "factory(01): red\n\nFactory-Agent: factory-developer\n"
        "Factory-Ticket: 01\nFactory-Phase: red",
    )
    next_step(project, "demo", factory_root=fake_factory)
    return project


def test_light_passage_vert_termine_le_ticket(light_project: Path, fake_factory: Path) -> None:
    (light_project / "app.py").write_text("ETAT = 'vert'\n")
    (light_project / "outil.py").write_text("X = 1\n")  # hors plan : pas d'architecture.md
    result = advance(light_project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons
    assert result.phase == "done"
    state = json.loads((light_project / FEATURE / "state.json").read_text())
    assert state["tickets"]["01"]["phase"] == "done"
    ticket = (light_project / FEATURE / "tickets" / "01-ticket.md").read_text()
    assert "Status: done" in ticket
    assert git(light_project, "log", "-1", "--format=%s").startswith("factory(01): green")
