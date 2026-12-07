"""factory tests-fix : correction d'un test faux par l'orchestrateur, à l'étape code."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory import gitops
from factory.cli import main
from factory.guards import GuardContext
from factory.guards.software_engineer import check_software_engineer
from factory.tests_fix import commit_tests_fix

FEATURE = Path("docs/features/demo")
RED = (
    "factory(01): red\n\nFactory-Agent: factory-developer\n"
    "Factory-Ticket: 01\nFactory-Phase: red\nFactory-Feature: demo\n"
)


def _project(make_project: ProjectFactory, phase: str) -> Path:
    project = make_project(T("01", status="in-progress"))
    (project / "Makefile").write_text("check:\n\t@grep -q vert app.py\n")
    (project / "app.py").write_text("ETAT = 'rouge'\n")
    (project / "tests").mkdir()
    (project / "tests" / "test_app.py").write_text("def test_app():\n    assert 1 == 2\n")
    (project / FEATURE / "state.json").write_text(
        json.dumps({"feature": "demo", "tickets": {"01": {"phase": phase}}})
    )
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", RED)
    return project


@pytest.fixture
def project(make_project: ProjectFactory) -> Path:
    """Ticket 01 en phase code ; le code est écrit, un test du commit rouge est corrigé."""
    project = _project(make_project, "code")
    (project / "app.py").write_text("ETAT = 'vert'\n")
    (project / "tests" / "test_app.py").write_text("def test_app():\n    assert 1 == 1\n")
    return project


def _ctx(project: Path) -> GuardContext:
    return GuardContext(project, "demo", "01", "factory-developer", project)


def test_sans_tests_fix_la_garde_refuse_le_test_corrige(project: Path) -> None:
    verdict = check_software_engineer(_ctx(project))
    assert any("tests modifiés depuis le commit rouge" in r for r in verdict.reasons)


def test_le_tests_fix_commite_seulement_les_tests_et_devient_la_reference_rouge(
    project: Path,
) -> None:
    result = commit_tests_fix(project, "demo", "01", "test_app contredit le ticket précédent")
    assert result.ok, result.message
    assert result.sha is not None
    committed = git(project, "show", "--name-only", "--format=", "HEAD").split()
    assert "tests/test_app.py" in committed
    assert "app.py" not in committed
    assert "app.py" in gitops.changed_since(project, "HEAD")
    assert gitops.latest_red(project, "demo", "01") == result.sha
    assert gitops.factory_commits(project, "demo", "01")[0][1] == "tests-fix-1"
    verdict = check_software_engineer(_ctx(project))
    assert verdict.ok, verdict.reasons


def test_le_tests_fix_est_note_au_journal(project: Path) -> None:
    commit_tests_fix(project, "demo", "01", "hôte en collision")
    text = (project / "docs" / "journal.md").read_text()
    assert "tests-fix manuel (tests-fix-1) : hôte en collision" in text


def test_hors_phase_code_le_tests_fix_est_refuse(make_project: ProjectFactory) -> None:
    project = _project(make_project, "review")
    (project / "tests" / "test_app.py").write_text("def test_app():\n    assert 1 == 1\n")
    result = commit_tests_fix(project, "demo", "01", "raison")
    assert not result.ok
    assert "phase review" in result.message


def test_sans_test_modifie_le_tests_fix_est_refuse(make_project: ProjectFactory) -> None:
    project = _project(make_project, "code")
    (project / "app.py").write_text("ETAT = 'vert'\n")
    result = commit_tests_fix(project, "demo", "01", "raison")
    assert not result.ok
    assert "aucun fichier de test" in result.message


def test_sans_raison_le_tests_fix_est_refuse(project: Path) -> None:
    result = commit_tests_fix(project, "demo", "01", "  ")
    assert not result.ok


def test_la_cli_expose_tests_fix(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["tests-fix", "demo", "01", "raison", "--project", str(project)])
    assert code == 0
    assert "tests-fix-1" in capsys.readouterr().out
