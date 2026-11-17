"""Ticket 18 — tickets de documentation menés par l'architecte."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.init import init
from factory.next_step import Step, next_step
from factory.tickets import parse_ticket

FEATURE = Path("docs/features/demo")
ARCHITECT = "factory-architect"


@pytest.fixture
def project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    project = make_project(T("01"))
    ticket = project / FEATURE / "tickets" / "01-ticket.md"
    ticket.write_text(
        ticket.read_text().replace("Security boundary: no\n", "Security boundary: no\nKind: docs\n")
    )
    (project / "app.py").write_text("print('existant')\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "ticket de documentation")
    return project


def test_next_confie_un_ticket_docs_a_l_architecte(project: Path, fake_factory: Path) -> None:
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step)
    assert (step.agent, step.phase) == (ARCHITECT, "docs")


def test_passage_honnete_termine_le_ticket(project: Path, fake_factory: Path) -> None:
    next_step(project, "demo", factory_root=fake_factory)
    (project / "docs" / "architecture.md").write_text("# Architecture\n\n## Modules\n- app\n")
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons
    message = git(project, "log", "-1", "--format=%B")
    assert message.startswith("factory(01): docs")
    assert f"Factory-Agent: {ARCHITECT}" in message
    state = json.loads((project / FEATURE / "state.json").read_text())
    assert state["tickets"]["01"]["phase"] == "done"
    assert parse_ticket(project / FEATURE / "tickets" / "01-ticket.md").status == "done"


def test_un_fichier_hors_documentation_est_refuse(project: Path, fake_factory: Path) -> None:
    next_step(project, "demo", factory_root=fake_factory)
    (project / "docs" / "architecture.md").write_text("# Architecture\n")
    (project / "app.py").write_text("print('modifié')\n")
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok and "app.py" in " ".join(result.reasons)


def test_init_cree_le_ticket_01_pret_et_de_documentation(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("print('existant')\n")
    init(tmp_path)
    ticket = parse_ticket(tmp_path / "docs/features/socle/tickets/01-documenter-existant.md")
    assert (ticket.status, ticket.kind) == ("ready", "docs")
