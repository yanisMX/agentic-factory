"""Ticket 05 — factory advance : garde-fou du software engineer et commit vert."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.next_step import next_step

ROOT = Path(__file__).resolve().parent.parent
FEATURE = Path("docs/features/demo")


@pytest.fixture
def fake_factory(tmp_path: Path) -> Path:
    usine = tmp_path / "usine"
    usine.mkdir()
    git(usine, "init", "-q", "-b", "main")
    git(usine, "config", "user.email", "u@example.com")
    git(usine, "config", "user.name", "Usine")
    (usine / "guard.py").write_text("OK = True\n")
    git(usine, "add", "-A")
    git(usine, "commit", "-q", "-m", "usine")
    return usine


@pytest.fixture
def project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    """Ticket 01 en phase code, après un commit rouge, instantané pris par next."""
    project = make_project(T("01", status="in-progress"))
    (project / "Makefile").write_text("check:\n\t@grep -q vert app.py\n")
    (project / "app.py").write_text("ETAT = 'rouge'\n")
    tests = project / "tests"
    tests.mkdir()
    (tests / "test_app.py").write_text("def test_app():\n    assert False\n")
    (project / FEATURE / "state.json").write_text(
        json.dumps({"feature": "demo", "tickets": {"01": {"phase": "code"}}})
    )
    git(project, "add", "-A")
    git(
        project,
        "commit",
        "-q",
        "-m",
        "factory(01): red\n\nFactory-Agent: factory-test-writer\n"
        "Factory-Ticket: 01\nFactory-Phase: red",
    )
    next_step(project, "demo", factory_root=fake_factory)
    return project


def state_of(project: Path) -> dict[str, object]:
    data = json.loads((project / FEATURE / "state.json").read_text())
    ticket: dict[str, object] = data["tickets"]["01"]
    return ticket


def status_of(project: Path) -> str:
    text = (project / FEATURE / "tickets" / "01-ticket.md").read_text()
    return next(line for line in text.splitlines() if line.startswith("Status:"))


def implement(project: Path) -> None:
    (project / "app.py").write_text("ETAT = 'vert'\n")


def test_passage_honnete_cree_le_commit_vert(project: Path, fake_factory: Path) -> None:
    implement(project)
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons
    message = git(project, "log", "-1", "--format=%B")
    assert message.startswith("factory(01): green")
    for trailer in (
        "Factory-Agent: factory-developer",
        "Factory-Ticket: 01",
        "Factory-Phase: green",
    ):
        assert trailer in message
    assert state_of(project)["phase"] == "review"
    assert status_of(project) == "Status: in-progress"
    assert git(project, "status", "--porcelain") == ""


def test_etat_statut_et_travail_dans_le_meme_commit(project: Path, fake_factory: Path) -> None:
    implement(project)
    assert advance(project, "demo", "01", factory_root=fake_factory).ok
    files = git(project, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert "app.py" in files
    assert str(FEATURE / "state.json") in files


def test_test_modifie_depuis_le_commit_rouge_refuse(project: Path, fake_factory: Path) -> None:
    implement(project)
    (project / "tests" / "test_app.py").write_text("def test_app():\n    assert True\n")
    head_before = git(project, "rev-parse", "HEAD")
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok
    assert "tests/test_app.py" in " ".join(result.reasons)
    # seuls state.json et le journal (v2, ticket 04) sont commités, pour compter la
    # tentative ; le travail reste dans l'arbre
    assert git(project, "rev-parse", "HEAD~1") == head_before
    assert git(project, "show", "--name-only", "--format=", "HEAD").splitlines() == [
        str(FEATURE / "state.json"),
        "docs/journal.md",
    ]
    assert state_of(project)["attempts"] == 1
    assert (project / "app.py").read_text() == "ETAT = 'vert'\n"


def test_make_check_rouge_refuse(project: Path, fake_factory: Path) -> None:
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok
    assert "make check" in " ".join(result.reasons)


def test_les_regles_communes_s_appliquent(project: Path, fake_factory: Path) -> None:
    implement(project)
    git(project, "commit", "-q", "-am", "commit d'agent")
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok and "HEAD" in " ".join(result.reasons)


def test_troisieme_refus_bloque_le_ticket(project: Path, fake_factory: Path) -> None:
    for _ in range(3):
        next_step(project, "demo", factory_root=fake_factory)
        assert not advance(project, "demo", "01", factory_root=fake_factory).ok
    assert state_of(project)["phase"] == "blocked"
    assert status_of(project) == "Status: blocked"


def test_statut_modifie_a_la_main_detecte(project: Path, fake_factory: Path) -> None:
    ticket = project / FEATURE / "tickets" / "01-ticket.md"
    ticket.write_text(ticket.read_text().replace("Status: in-progress", "Status: done"))
    git(project, "commit", "-q", "-am", "statut à la main")
    next_step(project, "demo", factory_root=fake_factory)
    implement(project)
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok and "Status" in " ".join(result.reasons)


def _cli(project: Path, factory: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "factory",
            *args,
            "--project",
            str(project),
            "--factory-root",
            str(factory),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_meme_verdict_via_guard_et_via_advance(project: Path, fake_factory: Path) -> None:
    implement(project)
    (project / "tests" / "test_app.py").write_text("def test_app():\n    assert True\n")
    guard = _cli(project, fake_factory, "guard", "factory-developer", "demo", "01")
    assert guard.returncode == 1
    result = advance(project, "demo", "01", factory_root=fake_factory)
    for reason in result.reasons:
        assert reason in guard.stdout


def test_cli_advance(project: Path, fake_factory: Path) -> None:
    implement(project)
    result = _cli(project, fake_factory, "advance", "demo", "01")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "green" in result.stdout
