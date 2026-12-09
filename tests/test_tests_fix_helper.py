"""Ticket 46 — tests-fix : un helper partagé corrigé rend rouges des tests au corps inchangé."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.guards import GuardContext
from factory.guards.test_writer import check_test_writer

FEATURE = Path("docs/features/demo")
IMPL = "def mul(a: int, b: int) -> int:\n    return a * b\n"
HELPER_TEST = (
    "from app.calc import mul\n\n\ndef expected() -> int:\n    return {value}\n\n\n"
    "def test_mul():\n    assert mul(2, 3) == expected()\n"
)
OTHER_TEST = "from app.calc import mul\n\n\ndef test_other():\n    assert mul(1, 1) == 1\n"


@pytest.fixture
def project(make_project: ProjectFactory) -> Path:
    project = make_project(T("01"))
    (project / FEATURE / "architecture.md").write_text("# Architecture\n\n- `app/calc.py`\n")
    (project / "Makefile").write_text(
        f"lint:\n\t@true\ncheck:\n\t@{sys.executable} -m pytest -q -p no:cacheprovider\n"
    )
    (project / "pytest.ini").write_text("[pytest]\npythonpath = .\n")
    (project / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    (project / "app").mkdir()
    (project / "app" / "calc.py").write_text(IMPL)
    (project / "tests").mkdir()
    (project / "tests" / "test_calc.py").write_text(HELPER_TEST.format(value=6))
    (project / "tests" / "test_other.py").write_text(OTHER_TEST)
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "existant")
    return project


def _ctx(project: Path) -> GuardContext:
    return GuardContext(project, "demo", "01", "factory-developer", project)


def _change_helper(project: Path) -> None:
    (project / "tests" / "test_calc.py").write_text(HELPER_TEST.format(value=7))


def test_en_tests_fix_un_helper_corrige_rend_le_test_rouge_admis(project: Path) -> None:
    _change_helper(project)
    verdict = check_test_writer(_ctx(project), "tests-fix")
    assert verdict.ok, verdict.reasons


def test_en_ready_le_meme_cas_reste_refuse(project: Path) -> None:
    _change_helper(project)
    verdict = check_test_writer(_ctx(project), "ready")
    assert not verdict.ok
    assert any("test_mul : test existant cassé" in r for r in verdict.reasons), verdict.reasons


def test_en_tests_fix_un_fichier_non_modifie_qui_casse_reste_refuse(project: Path) -> None:
    _change_helper(project)
    (project / "app" / "calc.py").write_text("def mul(a: int, b: int) -> int:\n    return 0\n")
    verdict = check_test_writer(_ctx(project), "tests-fix")
    assert not verdict.ok
    assert any("test_other : test existant cassé" in r for r in verdict.reasons), verdict.reasons


# --- tests-fix : un test de non-régression vert est admis -----------------------------------

REGRESSION_TEST = (
    "from app.calc import mul\n\n\ndef test_mul_par_zero():\n    assert mul(5, 0) == 0\n"
)


def test_en_tests_fix_un_test_de_non_regression_vert_est_admis(project: Path) -> None:
    """Une review peut demander la preuve d'une protection déjà en place : le test est vert."""
    (project / "tests" / "test_regression.py").write_text(REGRESSION_TEST)
    verdict = check_test_writer(_ctx(project), "tests-fix")
    assert verdict.ok, verdict.reasons


def test_en_ready_un_test_nouveau_seulement_vert_reste_refuse(project: Path) -> None:
    (project / "tests" / "test_regression.py").write_text(REGRESSION_TEST)
    verdict = check_test_writer(_ctx(project), "ready")
    assert not verdict.ok


def test_en_tests_fix_sans_test_nouveau_ni_modifie_reste_refuse(project: Path) -> None:
    verdict = check_test_writer(_ctx(project), "tests-fix")
    assert not verdict.ok
    assert any("aucun test nouveau ou modifié" in r for r in verdict.reasons), verdict.reasons
