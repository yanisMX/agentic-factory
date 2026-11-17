"""Ticket 06 — repérage des nouveaux tests et de leur issue."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from conftest import git

from factory.testdiff import TestDelta, classify_tests

PYTEST = (sys.executable, "-m", "pytest")

BASE = """\
def test_un():
    assert True


def test_deux():
    assert True


def test_supprime():
    assert True


class TestGroupe:
    def test_methode(self):
        assert True
"""

AFTER = """\
import pytest

from app import calcule


def test_un():
    assert   True   # reformaté seulement


def test_deux():
    assert 1 == 2


def test_trois():
    calcule()


class TestGroupe:
    def test_methode(self):
        assert True


@pytest.mark.parametrize("n", [1, 2])
def test_param(n):
    assert n == 0


@pytest.mark.factory_green_ok(reason="caractérise le comportement existant")
def test_vert_justifie():
    assert True


@pytest.mark.factory_green_ok
def test_vert_sans_justification():
    assert True
"""


@pytest.fixture
def delta(tmp_path: Path) -> TestDelta:
    project = tmp_path / "projet"
    (project / "tests").mkdir(parents=True)
    git(project, "init", "-q", "-b", "main")
    git(project, "config", "user.email", "t@example.com")
    git(project, "config", "user.name", "T")
    (project / "app.py").write_text("def calcule():\n    raise NotImplementedError\n")
    (project / "tests" / "test_a.py").write_text(BASE)
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "base")
    base = git(project, "rev-parse", "HEAD")
    (project / "tests" / "test_a.py").write_text(AFTER)
    (project / "tests" / "test_import.py").write_text("import module_inexistant\n")
    (project / "tests" / "test_syntaxe.py").write_text("def test_x(:\n    pass\n")
    (project / "pytest.ini").write_text("[pytest]\npythonpath = .\n")
    return classify_tests(project, base, pytest_cmd=PYTEST)


A = "tests/test_a.py"


def test_un_test_seulement_reformate_est_inchange(delta: TestDelta) -> None:
    assert f"{A}::test_un" in delta.unchanged
    assert f"{A}::TestGroupe::test_methode" in delta.unchanged


def test_un_test_dont_le_corps_change_est_modifie(delta: TestDelta) -> None:
    assert f"{A}::test_deux" in delta.new_or_changed


def test_un_test_ajoute_est_nouveau(delta: TestDelta) -> None:
    assert f"{A}::test_trois" in delta.new_or_changed
    assert {f"{A}::test_param[1]", f"{A}::test_param[2]"} <= delta.new_or_changed


def test_un_test_supprime_est_signale(delta: TestDelta) -> None:
    assert f"{A}::test_supprime" in delta.removed


def test_issue_et_type_d_exception_de_chaque_test(delta: TestDelta) -> None:
    r = delta.results
    assert (r[f"{A}::test_un"].outcome, r[f"{A}::test_un"].exc_type) == ("passed", None)
    assert r[f"{A}::test_deux"].exc_type == "AssertionError"
    assert r[f"{A}::test_trois"].exc_type == "NotImplementedError"
    assert r[f"{A}::test_param[1]"].exc_type == "AssertionError"


def test_erreur_d_import_d_un_fichier_de_test(delta: TestDelta) -> None:
    result = delta.results["tests/test_import.py"]
    assert result.outcome == "error"
    assert result.exc_type == "ModuleNotFoundError"
    assert "tests/test_import.py" in delta.new_or_changed


def test_erreur_de_syntaxe_d_un_fichier_de_test(delta: TestDelta) -> None:
    result = delta.results["tests/test_syntaxe.py"]
    assert result.outcome == "error"
    assert result.exc_type == "SyntaxError"


def test_marqueur_vert_d_avance(delta: TestDelta) -> None:
    justified = delta.results[f"{A}::test_vert_justifie"]
    assert (
        justified.green_ok and justified.green_ok_reason == "caractérise le comportement existant"
    )
    assert f"{A}::test_vert_sans_justification" in delta.unjustified_markers
    assert f"{A}::test_vert_justifie" not in delta.unjustified_markers
