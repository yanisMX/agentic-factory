"""Ticket 56 : un statut de ticket inconnu donne un message, pas une trace Python."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.cli import main

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = {"draft", "ready", "in-progress", "done", "blocked"}


def _check_line(err: str) -> None:
    assert "01" in err and ".md" in err, err
    assert "« backlog »" in err, err
    for status in ("draft", "ready", "done", "blocked"):
        assert status in err, err


def test_next_refuse_un_statut_inconnu_sans_trace(
    make_project: ProjectFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    project = make_project(T("01", status="backlog"))
    assert main(["next", "demo", "--project", str(project)]) == 1
    _check_line(capsys.readouterr().err)


def test_advance_refuse_un_statut_inconnu_sans_commit(
    make_project: ProjectFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    project = make_project(T("01", status="backlog"))
    head = git(project, "rev-parse", "HEAD")
    assert main(["advance", "demo", "01", "--project", str(project)]) == 1
    _check_line(capsys.readouterr().err)
    assert git(project, "rev-parse", "HEAD") == head


@pytest.mark.factory_green_ok(reason="témoin : un ticket draft reste lisible")
def test_next_accepte_un_ticket_draft(
    make_project: ProjectFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    project = make_project(T("01", status="draft"))
    assert main(["next", "demo", "--project", str(project)]) == 0
    assert "Traceback" not in capsys.readouterr().err


def test_les_tickets_de_l_usine_suivent_le_contrat() -> None:
    tickets = sorted((ROOT / "docs" / "features" / "agentic-factory" / "tickets").glob("*.md"))
    statuses = {p.name: re.search(r"^Status: (.+)$", p.read_text(), re.M) for p in tickets}
    wrong = {name: m.group(1) for name, m in statuses.items() if m and m.group(1) not in CONTRACT}
    assert wrong == {}
