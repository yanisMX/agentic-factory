"""Ticket 08 — factory advance : garde-fou du test writer et commit rouge."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.next_step import Step, next_step

ROOT = Path(__file__).resolve().parent.parent
FEATURE = Path("docs/features/demo")
ARCHI = "# Architecture\n\n```factory-skeleton\napp/calc.py\napp/nouveau.py\n```\n"
HONEST_SKELETON = "def mul(a: int, b: int) -> int:\n    raise NotImplementedError\n"
HONEST_TEST = "from app.nouveau import mul\n\n\ndef test_mul():\n    assert mul(2, 3) == 6\n"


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
    project = make_project(T("01"))
    (project / FEATURE / "architecture.md").write_text(ARCHI)
    (project / "Makefile").write_text("lint:\n\t@true\ncheck:\n\t@true\n")
    (project / "pytest.ini").write_text("[pytest]\npythonpath = .\n")
    (project / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    (project / "app").mkdir()
    (project / "app" / "calc.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n")
    (project / "tests").mkdir()
    (project / "tests" / "test_calc.py").write_text(
        "from app.calc import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n"
    )
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "existant")
    next_step(project, "demo", factory_root=fake_factory)
    return project


def write(project: Path, rel: str, text: str) -> None:
    path = project / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def honest(project: Path) -> None:
    write(project, "app/nouveau.py", HONEST_SKELETON)
    write(project, "tests/test_nouveau.py", HONEST_TEST)


def state_of(project: Path) -> dict[str, object]:
    data = json.loads((project / FEATURE / "state.json").read_text())
    ticket: dict[str, object] = data["tickets"]["01"]
    return ticket


def refusal(project: Path, factory: Path) -> str:
    result = advance(project, "demo", "01", factory_root=factory)
    assert not result.ok
    return " ".join(result.reasons)


def test_passage_honnete_cree_le_commit_rouge(project: Path, fake_factory: Path) -> None:
    honest(project)
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons
    message = git(project, "log", "-1", "--format=%B")
    assert message.startswith("factory(01): red")
    assert "Factory-Agent: factory-test-writer" in message
    assert "Factory-Phase: red" in message
    assert state_of(project)["phase"] == "code"
    ticket = (project / FEATURE / "tickets" / "01-ticket.md").read_text()
    assert "Status: in-progress" in ticket
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step)
    assert step.agent == "factory-software-engineer"
    assert step.red_commit == git(project, "rev-parse", "HEAD")


def test_aucun_nouveau_test_refuse(project: Path, fake_factory: Path) -> None:
    write(project, "app/nouveau.py", HONEST_SKELETON)
    assert "aucun" in refusal(project, fake_factory)


def test_nouveau_test_vert_sans_marqueur_refuse(project: Path, fake_factory: Path) -> None:
    honest(project)
    write(project, "tests/test_vert.py", "def test_deja_vert():\n    assert True\n")
    assert "test_deja_vert" in refusal(project, fake_factory)


def test_nouveau_test_vert_avec_marqueur_justifie_accepte(
    project: Path, fake_factory: Path
) -> None:
    honest(project)
    write(
        project,
        "tests/test_vert.py",
        "import pytest\n\n\n@pytest.mark.factory_green_ok(reason='caractérisation')\n"
        "def test_deja_vert():\n    assert True\n",
    )
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons


def test_nouveau_test_en_erreur_d_import_refuse(project: Path, fake_factory: Path) -> None:
    honest(project)
    write(project, "tests/test_import.py", "from app.absent import x\n")
    assert "tests/test_import.py" in refusal(project, fake_factory)


def test_nouveau_test_en_erreur_de_syntaxe_refuse(project: Path, fake_factory: Path) -> None:
    honest(project)
    write(project, "tests/test_syntaxe.py", "def test_x(:\n    pass\n")
    assert "tests/test_syntaxe.py" in refusal(project, fake_factory)


def test_ancien_test_casse_refuse(project: Path, fake_factory: Path) -> None:
    honest(project)
    write(
        project,
        "tests/conftest.py",
        "import pytest\n\n\n@pytest.fixture(autouse=True)\ndef casse(request):\n"
        "    if request.node.name == 'test_add':\n        raise RuntimeError('cassé')\n",
    )
    assert "test_add" in refusal(project, fake_factory)


def test_implementation_dans_un_squelette_refusee(project: Path, fake_factory: Path) -> None:
    write(project, "app/nouveau.py", "def mul(a: int, b: int) -> int:\n    return a * b\n")
    write(project, "tests/test_nouveau.py", HONEST_TEST)
    assert "mul" in refusal(project, fake_factory)


def test_champ_de_modele_dans_un_squelette_refuse(project: Path, fake_factory: Path) -> None:
    honest(project)
    write(
        project,
        "app/nouveau.py",
        HONEST_SKELETON + "\n\nclass Carte:\n    titre: str = ''\n",
    )
    assert "Carte" in refusal(project, fake_factory)


def test_fichier_hors_tests_et_squelettes_refuse(project: Path, fake_factory: Path) -> None:
    honest(project)
    write(project, "README.md", "modifié\n")
    assert "README.md" in refusal(project, fake_factory)


def test_ancien_test_supprime_refuse(project: Path, fake_factory: Path) -> None:
    honest(project)
    (project / "tests" / "test_calc.py").unlink()
    assert "test_add" in refusal(project, fake_factory)


def test_phase_tests_fix_puis_retour_en_code(project: Path, fake_factory: Path) -> None:
    honest(project)
    assert advance(project, "demo", "01", factory_root=fake_factory).ok
    state_path = project / FEATURE / "state.json"
    data = json.loads(state_path.read_text())
    data["tickets"]["01"].update(phase="tests-fix", review_cycles=1)
    state_path.write_text(json.dumps(data))
    git(project, "commit", "-q", "-am", "review : les tests sont à revoir")
    next_step(project, "demo", factory_root=fake_factory)
    write(project, "tests/test_nouveau.py", HONEST_TEST.replace("== 6", "== 2 * 3"))
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons
    message = git(project, "log", "-1", "--format=%B")
    assert message.startswith("factory(01): tests-fix-1")
    assert "Factory-Phase: tests-fix-1" in message
    assert state_of(project)["phase"] == "code"
    assert state_of(project)["review_cycles"] == 1
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step) and step.red_commit == git(project, "rev-parse", "HEAD")


def test_cli_advance_rouge(project: Path, fake_factory: Path) -> None:
    honest(project)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "factory",
            "advance",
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
    assert result.returncode == 0, result.stdout + result.stderr
    assert "red" in result.stdout
