"""v2, ticket 02 : garde rouge par critère, sans squelettes, marqueur ni garde d'architecture."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.next_step import next_step

ROOT = Path(__file__).resolve().parent.parent
FEATURE = Path("docs/features/demo")
TICKET = (
    "# 01: Ticket 01\n\nStatus: ready\nBlocked by: None\nSecurity boundary: no\n\n"
    "## Critères\n1. mul multiplie\n2. mul refuse un texte\n"
)
CRIT_1 = (
    "from app.nouveau import mul\n\n\n"
    "def test_critere_1_mul_multiplie():\n    assert mul(2, 3) == 6\n"
)
CRIT_2 = (
    "from app.calc import add\n\n\n"
    "def test_add_refuse_un_texte():\n"
    '    """critère 2 : refus d\'un texte."""\n'
    "    assert add('a', 1) is None\n"
)
CONTROL = "from app.calc import add\n\n\ndef test_add_reste_juste():\n    assert add(1, 2) == 3\n"


@pytest.fixture
def project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    project = make_project(T("01"))
    (project / FEATURE / "tickets" / "01-ticket.md").write_text(TICKET)
    (project / FEATURE / "architecture.md").write_text(
        "# Architecture\n\n## Plan\n- `app/calc.py`\n"
    )
    (project / "Makefile").write_text("lint:\n\t@true\ncheck:\n\t@true\n")
    (project / "pytest.ini").write_text("[pytest]\npythonpath = .\n")
    (project / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    (project / "app").mkdir()
    (project / "app" / "__init__.py").write_text("")
    (project / "app" / "calc.py").write_text("def add(a, b):\n    return a + b\n")
    (project / "tests").mkdir()
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "existant")
    next_step(project, "demo", factory_root=fake_factory)
    return project


def write(project: Path, rel: str, text: str) -> None:
    path = project / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def red(project: Path, factory: Path) -> None:
    write(project, "tests/test_mul.py", CRIT_1)
    write(project, "tests/test_add.py", CRIT_2)
    result = advance(project, "demo", "01", factory_root=factory)
    assert result.ok, result.reasons


def test_critere_1_chaque_critere_a_un_test_rouge_import_manquant_compris(
    project: Path, fake_factory: Path
) -> None:
    red(project, fake_factory)


def test_critere_2_un_critere_sans_test_rouge_est_nomme(project: Path, fake_factory: Path) -> None:
    write(project, "tests/test_mul.py", CRIT_1)
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok
    assert any("critère 2" in reason for reason in result.reasons), result.reasons
    assert not any("critère 1" in reason for reason in result.reasons), result.reasons


def test_critere_3_une_suite_qui_ne_se_lance_pas_est_refusee(
    project: Path, fake_factory: Path
) -> None:
    write(project, "tests/test_mul.py", CRIT_1)
    write(project, "tests/test_add.py", CRIT_2)
    write(project, "tests/conftest.py", "def (:\n")
    assert not advance(project, "demo", "01", factory_root=fake_factory).ok


def test_critere_4_un_temoin_vert_sans_marqueur_est_accepte(
    project: Path, fake_factory: Path
) -> None:
    write(project, "tests/test_controle.py", CONTROL)
    red(project, fake_factory)


def test_critere_5_squelettes_et_marqueur_n_existent_plus() -> None:
    assert importlib.util.find_spec("factory.skeleton") is None
    for module in ("pytest_plugin.py", "testdiff.py", "vitest.py", "guards/test_writer.py"):
        assert "green_ok" not in (ROOT / "factory" / module).read_text(), module


def test_critere_6_un_test_rouge_modifie_au_vert_est_refuse(
    project: Path, fake_factory: Path
) -> None:
    red(project, fake_factory)
    next_step(project, "demo", factory_root=fake_factory)
    write(project, "app/nouveau.py", "def mul(a, b):\n    return a * b\n")
    write(project, "tests/test_add.py", CRIT_2.replace("is None", "== 'a1'"))
    write(
        project,
        "app/calc.py",
        "def add(a, b):\n    return f'{a}{b}' if isinstance(a, str) else a + b\n",
    )
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok
    assert any("tests/test_add.py" in reason for reason in result.reasons), result.reasons


@pytest.mark.parametrize("architecture", ["# Architecture\n\n## Plan\n- `app/calc.py`\n", "# A\n"])
def test_critere_7_et_8_un_fichier_hors_plan_sans_note_est_accepte(
    project: Path, fake_factory: Path, architecture: str
) -> None:
    red(project, fake_factory)
    write(project, str(FEATURE / "architecture.md"), architecture)
    git(project, "add", "-A")
    git(project, "commit", "-q", "--allow-empty", "-m", "plan sans note")
    next_step(project, "demo", factory_root=fake_factory)
    write(project, "app/nouveau.py", "def mul(a, b):\n    return a * b\n")
    write(project, "app/hors_plan.py", "VALEUR = 1\n")
    write(
        project,
        "app/calc.py",
        "def add(a, b):\n    return None if isinstance(a, str) else a + b\n",
    )
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons
