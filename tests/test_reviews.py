"""Ticket 09 — reviews, cycles et statistiques."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.next_step import next_step
from factory.stats import blocking_defects

ROOT = Path(__file__).resolve().parent.parent
FEATURE = Path("docs/features/demo")
REVIEWS = FEATURE / "reviews"

CLEAN = (
    "# Review\n\nStatus: clean\n\n## Standards et spec\n- [minor] [style] nommage\n\n## Sécurité\n"
)
BLOCKING_CODE = (
    "# Review\n\nStatus: blocking\n\n## Standards et spec\n"
    "- [blocking] [bug] division par zéro\n- [minor] [style] nommage\n\n## Sécurité\n"
)
BLOCKING_TESTS = (
    "# Review\n\nStatus: blocking\n\n## Standards et spec\n"
    "- [blocking] [couverture] [tests] cas limite non testé\n\n## Sécurité\n"
)


def setup_review(project: Path, factory: Path, **fields: object) -> None:
    state = {"phase": "review", **fields}
    (project / FEATURE / "state.json").write_text(
        json.dumps({"feature": "demo", "tickets": {"01": state}})
    )
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "en review")
    next_step(project, "demo", factory_root=factory)


@pytest.fixture
def project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    project = make_project(T("01", status="in-progress"))
    setup_review(project, fake_factory)
    return project


@pytest.fixture
def secured(make_project: ProjectFactory, fake_factory: Path) -> Path:
    project = make_project(T("01", status="in-progress", security="yes"))
    setup_review(project, fake_factory)
    return project


def write_review(project: Path, name: str, text: str) -> None:
    path = project / REVIEWS / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def state_of(project: Path) -> dict[str, object]:
    data = json.loads((project / FEATURE / "state.json").read_text())
    ticket: dict[str, object] = data["tickets"]["01"]
    return ticket


def status_of(project: Path) -> str:
    text = (project / FEATURE / "tickets" / "01-ticket.md").read_text()
    return next(line for line in text.splitlines() if line.startswith("Status:"))


def go(project: Path, factory: Path) -> bool:
    return advance(project, "demo", "01", factory_root=factory).ok


def test_review_propre_sans_securite_termine_le_ticket(project: Path, fake_factory: Path) -> None:
    write_review(project, "01-1.md", CLEAN)
    assert go(project, fake_factory)
    assert state_of(project)["phase"] == "done"
    assert status_of(project) == "Status: done"
    message = git(project, "log", "-1", "--format=%B")
    assert message.startswith("factory(01): review-1")
    assert "Factory-Agent: factory-reviewer" in message
    assert "Factory-Phase: review-1" in message
    files = git(project, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert str(REVIEWS / "01-1.md") in files


def test_review_propre_avec_securite_passe_en_review_securite(
    secured: Path, fake_factory: Path
) -> None:
    write_review(secured, "01-1.md", CLEAN)
    assert go(secured, fake_factory)
    assert state_of(secured)["phase"] == "security-review"
    next_step(secured, "demo", factory_root=fake_factory)
    write_review(secured, "01-security-1.md", CLEAN)
    assert go(secured, fake_factory)
    assert state_of(secured)["phase"] == "done"
    message = git(secured, "log", "-1", "--format=%B")
    assert "Factory-Phase: security-1" in message
    assert "Factory-Agent: factory-security-reviewer" in message


def test_review_bloquante_sur_les_tests_renvoie_au_test_writer(
    project: Path, fake_factory: Path
) -> None:
    write_review(project, "01-1.md", BLOCKING_TESTS)
    assert go(project, fake_factory)
    assert state_of(project)["phase"] == "tests-fix"
    assert state_of(project)["review_cycles"] == 1


def test_review_bloquante_sur_le_code_renvoie_au_software_engineer(
    project: Path, fake_factory: Path
) -> None:
    write_review(project, "01-1.md", BLOCKING_CODE)
    assert go(project, fake_factory)
    assert state_of(project)["phase"] == "code"


def test_troisieme_review_bloquante_bloque_le_ticket(
    make_project: ProjectFactory, fake_factory: Path
) -> None:
    project = make_project(T("01", status="in-progress"))
    setup_review(project, fake_factory, review_cycles=2)
    write_review(project, "01-3.md", BLOCKING_CODE)
    assert go(project, fake_factory)
    assert state_of(project)["phase"] == "blocked"
    assert status_of(project) == "Status: blocked"


def test_review_absente_refusee_sans_transition(project: Path, fake_factory: Path) -> None:
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok
    assert str(REVIEWS / "01-1.md") in " ".join(result.reasons)
    assert state_of(project)["phase"] == "review"


def test_reviewer_qui_modifie_un_autre_fichier_refuse(project: Path, fake_factory: Path) -> None:
    write_review(project, "01-1.md", CLEAN)
    (project / "app.py").write_text("x = 1\n")
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok and "app.py" in " ".join(result.reasons)


def test_statut_incoherent_avec_les_defauts_refuse(project: Path, fake_factory: Path) -> None:
    write_review(project, "01-1.md", BLOCKING_CODE.replace("Status: blocking", "Status: clean"))
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok and "Status" in " ".join(result.reasons)


def test_statistiques_des_defauts_bloquants(make_project: ProjectFactory) -> None:
    project = make_project(T("01"), T("02"))
    write_review(project, "01-1.md", BLOCKING_CODE)
    write_review(project, "01-2.md", BLOCKING_TESTS)
    write_review(project, "02-1.md", BLOCKING_CODE)
    write_review(project, "02-2.md", CLEAN)
    stats = blocking_defects(project, "demo")
    assert stats.by_category == {"bug": 2, "couverture": 1}
    assert stats.by_ticket == {"01": 2, "02": 1}


def test_cli_stats(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    write_review(project, "01-1.md", BLOCKING_CODE)
    result = subprocess.run(
        [sys.executable, "-m", "factory", "stats", "demo", "--project", str(project)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "bug" in result.stdout and "01" in result.stdout


def test_cli_guard_du_reviewer_autorise_son_fichier(project: Path, fake_factory: Path) -> None:
    write_review(project, "01-1.md", CLEAN)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "factory",
            "guard",
            "factory-reviewer",
            "demo",
            "01",
            "--project",
            str(project),
            "--factory-root",
            str(fake_factory),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout
