"""v2, ticket 03 : le garde lance la suite en parallèle quand pytest-xdist est installé."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from conftest import git

from factory.testdiff import classify_tests

PARALLEL = (sys.executable, "-m", "pytest")
SERIAL = (sys.executable, "-m", "pytest", "-p", "no:xdist")
WORKER = "import os\n\n\ndef test_worker():\n    assert os.environ.get('PYTEST_XDIST_WORKER')\n"
MIXED = (
    "import pytest\n\n\n"
    "def test_vert():\n    assert True\n\n\n"
    "def test_assertion():\n    assert 1 == 2\n\n\n"
    "def test_valeur():\n    raise ValueError('x')\n\n\n"
    "@pytest.mark.skip\ndef test_saute():\n    pass\n\n\n"
    "@pytest.fixture\ndef casse():\n    raise RuntimeError('fixture')\n\n\n"
    "def test_fixture(casse):\n    pass\n"
)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    project = tmp_path / "projet"
    (project / "tests").mkdir(parents=True)
    git(project, "init", "-q", "-b", "main")
    git(project, "config", "user.email", "t@example.com")
    git(project, "config", "user.name", "T")
    (project / "pytest.ini").write_text("[pytest]\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "base")
    return project


def test_critere_1_avec_xdist_la_suite_tourne_en_parallele(project: Path) -> None:
    (project / "tests" / "test_w.py").write_text(WORKER)
    delta = classify_tests(project, "HEAD", PARALLEL)
    assert delta.results["tests/test_w.py::test_worker"].outcome == "passed"


def test_critere_2_les_resultats_sont_les_memes_qu_en_serie(project: Path) -> None:
    (project / "tests" / "test_m.py").write_text(MIXED)
    (project / "tests" / "test_import.py").write_text("import module_absent\n")
    (project / "tests" / "test_w.py").write_text(WORKER)
    parallel = classify_tests(project, "HEAD", PARALLEL).results
    serial = classify_tests(project, "HEAD", SERIAL).results
    assert parallel.pop("tests/test_w.py::test_worker").outcome == "passed"
    assert serial.pop("tests/test_w.py::test_worker").outcome == "failed"
    assert parallel == serial
    assert parallel["tests/test_m.py::test_valeur"].exc_type == "ValueError"
    assert parallel["tests/test_import.py"].outcome == "error"


def test_critere_3_sans_xdist_le_garde_reste_en_serie(project: Path) -> None:
    (project / "tests" / "test_w.py").write_text(WORKER)
    delta = classify_tests(project, "HEAD", SERIAL)
    assert delta.results["tests/test_w.py::test_worker"].outcome == "failed"
