"""L'usine se construit elle-même : lanceurs et garde-fou de tests ne doivent pas
dépendre du dossier courant ni du dossier temporaire partagé de pytest."""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from conftest import git

from factory.install import install
from factory.testdiff import classify_tests

PYTEST = (sys.executable, "-m", "pytest")


@pytest.fixture(autouse=True)
def testing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FACTORY_TESTING", "1")


def test_le_lanceur_ignore_un_paquet_factory_du_dossier_courant(tmp_path: Path) -> None:
    home = tmp_path / "home"
    install(home, now=datetime(2026, 12, 8))
    launcher = home / ".claude" / "agentic-factory-bin" / "factory"
    projet = tmp_path / "projet"
    faux = projet / "factory"
    faux.mkdir(parents=True)
    (faux / "__init__.py").write_text("")
    (faux / "__main__.py").write_text("print('faux paquet du dossier courant')\n")
    result = subprocess.run(
        [str(launcher), "--version"], cwd=projet, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "agentic-factory 0.1.0"


NESTED = """\
import subprocess
import sys


def test_pytest_imbrique_ne_vide_pas_mon_dossier(tmp_path, tmp_path_factory):
    for i in range(5):
        sub = tmp_path_factory.mktemp(f"sous{i}")
        (sub / "test_x.py").write_text("def test_x(tmp_path):\\n    assert tmp_path.exists()\\n")
        subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(sub)],
                       cwd=sub, check=True, capture_output=True)
    (tmp_path / "apres.txt").write_text("ok")
"""


def test_le_garde_fou_garde_son_dossier_temporaire_face_a_pytest_imbrique(
    tmp_path: Path,
) -> None:
    projet = tmp_path / "projet"
    projet.mkdir()
    git(projet, "init", "-q", "-b", "main")
    git(projet, "config", "user.email", "test@example.com")
    git(projet, "config", "user.name", "Test")
    (projet / "test_imbrique.py").write_text(NESTED)
    git(projet, "add", ".")
    git(projet, "commit", "-qm", "base")
    delta = classify_tests(projet, "HEAD", PYTEST)
    nodeid = "test_imbrique.py::test_pytest_imbrique_ne_vide_pas_mon_dossier"
    assert delta.results[nodeid].outcome == "passed", delta.results[nodeid]


XDIST_VARS = ("PYTEST_XDIST_WORKER", "PYTEST_XDIST_WORKER_COUNT", "PYTEST_XDIST_TESTRUNUID")


def test_un_pytest_lance_par_l_usine_n_herite_pas_d_un_worker_xdist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from factory import runner

    for name in XDIST_VARS:
        monkeypatch.setenv(name, "gw0")
    show = (
        sys.executable,
        "-c",
        "import os; print([n for n in os.environ if n.startswith('PYTEST_XDIST_')])",
    )
    assert runner.run(tmp_path, *show).output.strip() == "[]"


NESTED_RUNNER = """\
import sys
from factory import runner


def test_des_pytest_lances_par_runner_ne_vident_pas_mon_dossier(tmp_path, tmp_path_factory):
    for i in range(5):
        sub = tmp_path_factory.mktemp(f"sous{i}")
        (sub / "test_x.py").write_text("def test_x(tmp_path):\\n    assert tmp_path.exists()\\n")
        out = runner.run(sub, sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider")
        assert out.returncode == 0, out.output
    (tmp_path / "apres.txt").write_text("ok")
"""


def test_chaque_commande_de_runner_a_son_propre_dossier_temporaire(tmp_path: Path) -> None:
    from factory import runner

    projet = tmp_path / "projet"
    projet.mkdir()
    (projet / "test_imbrique.py").write_text(NESTED_RUNNER)
    root = Path(__file__).resolve().parent.parent
    result = runner.run(
        projet,
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        env={"PYTHONPATH": str(root)},
    )
    assert result.returncode == 0, result.output[-2000:]
