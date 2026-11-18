"""Ticket 27 — un fichier source hors du plan exige une note dans « Changements d'architecture ».

Cas de kanban-agent (durcissement, ticket 02, revue 02-4) : l'ingénieur a modifié
`app/kanban/mcp_server.py`, absent du plan, sans toucher à la section.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.next_step import next_step

FEATURE = Path("docs/features/demo")
ARCHI = (
    "# Architecture\n\n## Plan\n- `app/kanban/board.py` : validation des budgets.\n\n"
    "## Changements d'architecture\n- Aucun.\n\n## Questions ouvertes\n- Aucune.\n"
)
NOTED = ARCHI.replace(
    "- Aucun.\n", "- `app/kanban/mcp_server.py` : type strict au bord de l'outil.\n"
)


@pytest.fixture
def project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    project = make_project(T("01", status="in-progress"))
    (project / FEATURE / "architecture.md").write_text(ARCHI)
    (project / "Makefile").write_text("check:\n\t@true\n")
    for name in ("board.py", "mcp_server.py"):
        (project / "app" / "kanban").mkdir(parents=True, exist_ok=True)
        (project / "app" / "kanban" / name).write_text("ETAT = 'rouge'\n")
    (project / FEATURE / "state.json").write_text(
        json.dumps({"feature": "demo", "tickets": {"01": {"phase": "code"}}})
    )
    git(project, "add", "-A")
    git(
        project,
        "commit",
        "-q",
        "-m",
        "factory(01): red\n\nFactory-Agent: factory-test-writer\nFactory-Ticket: 01\n"
        "Factory-Phase: red\nFactory-Feature: demo",
    )
    next_step(project, "demo", factory_root=fake_factory)
    return project


def _advance(project: Path, factory: Path) -> tuple[bool, str]:
    result = advance(project, "demo", "01", factory_root=factory)
    return result.ok, " ".join(result.reasons)


def test_unplanned_source_file_without_note_is_refused(project: Path, fake_factory: Path) -> None:
    (project / "app" / "kanban" / "mcp_server.py").write_text("ETAT = 'vert'\n")
    ok, reasons = _advance(project, fake_factory)
    assert not ok, "fichier hors du plan accepté sans note d'architecture"
    assert "app/kanban/mcp_server.py" in reasons, reasons
    assert "Changements d'architecture" in reasons, reasons


def test_unplanned_source_file_with_note_is_accepted(project: Path, fake_factory: Path) -> None:
    (project / "app" / "kanban" / "mcp_server.py").write_text("ETAT = 'vert'\n")
    (project / FEATURE / "architecture.md").write_text(NOTED)
    ok, reasons = _advance(project, fake_factory)
    assert ok, reasons


def test_planned_source_file_is_accepted(project: Path, fake_factory: Path) -> None:
    (project / "app" / "kanban" / "board.py").write_text("ETAT = 'vert'\n")
    ok, reasons = _advance(project, fake_factory)
    assert ok, reasons


def test_new_unplanned_source_file_is_refused(project: Path, fake_factory: Path) -> None:
    (project / "app" / "kanban" / "nouveau.py").write_text("X = 1\n")
    ok, reasons = _advance(project, fake_factory)
    assert not ok, "nouveau fichier hors du plan accepté sans note"
    assert "app/kanban/nouveau.py" in reasons, reasons


def test_docs_and_non_code_files_do_not_trigger(project: Path, fake_factory: Path) -> None:
    (project / "docs" / "notes.md").write_text("# Notes\n")
    (project / "README.md").write_text("# Projet\n")
    (project / FEATURE / "architecture.md").write_text(ARCHI + "\nDétail du plan.\n")
    ok, reasons = _advance(project, fake_factory)
    assert ok, reasons
