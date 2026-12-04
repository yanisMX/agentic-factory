"""v2, ticket 04 : journal du projet."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.cli import main
from factory.next_step import next_step

FEATURE = Path("docs/features/demo")
JOURNAL = Path("docs/journal.md")
HONEST_TEST = "from app.calc import mul\n\n\ndef test_mul():\n    assert mul(2, 3) == 6\n"
ARCHI = "# Architecture\n\n```factory-skeleton\napp/calc.py\n```\n"


@pytest.fixture(autouse=True)
def _no_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FACTORY_TOOL", raising=False)
    monkeypatch.delenv("FACTORY_MODEL", raising=False)


@pytest.fixture
def project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    project = make_project(T("01"))
    (project / FEATURE / "architecture.md").write_text(ARCHI)
    (project / "Makefile").write_text("lint:\n\t@true\ncheck:\n\t@true\n")
    (project / "pytest.ini").write_text("[pytest]\npythonpath = .\n")
    (project / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    (project / "app").mkdir()
    (project / "app" / "calc.py").write_text(
        "def mul(a: int, b: int) -> int:\n    raise NotImplementedError\n"
    )
    (project / "tests").mkdir()
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "existant")
    return project


def journal(project: Path) -> list[str]:
    path = project / JOURNAL
    return [line for line in path.read_text().splitlines() if line.startswith("- ")]


def committed_journal(project: Path) -> str:
    return git(project, "show", f"HEAD:{JOURNAL}")


def test_critere_1_next_ajoute_une_ligne(project: Path, fake_factory: Path) -> None:
    next_step(project, "demo", factory_root=fake_factory)
    (line,) = journal(project)
    assert "demo/01" in line and "ready" in line and "next" in line


def test_critere_1_advance_accepte_ajoute_une_ligne_commitee(
    project: Path, fake_factory: Path
) -> None:
    next_step(project, "demo", factory_root=fake_factory)
    (project / "tests" / "test_calc.py").write_text(HONEST_TEST)
    assert advance(project, "demo", "01", factory_root=fake_factory).ok
    lines = journal(project)
    assert len(lines) == 2 and "accepté" in lines[1]
    assert lines[1] in committed_journal(project)


def test_critere_1_advance_refuse_ajoute_une_ligne_commitee(
    project: Path, fake_factory: Path
) -> None:
    next_step(project, "demo", factory_root=fake_factory)
    assert not advance(project, "demo", "01", factory_root=fake_factory).ok
    lines = journal(project)
    assert len(lines) == 2 and "refusé" in lines[1]
    assert lines[1] in committed_journal(project)


def test_critere_1_la_lecture_d_une_revue_ajoute_une_ligne(
    project: Path, fake_factory: Path
) -> None:
    state = {"tickets": {"01": {"phase": "review", "security_boundary": False}}}
    (project / FEATURE / "state.json").write_text(json.dumps(state))
    (ticket,) = (project / FEATURE / "tickets").glob("01-*.md")
    ticket.write_text(ticket.read_text().replace("Status: ready", "Status: in-progress"))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "en revue")
    next_step(project, "demo", factory_root=fake_factory)
    reviews = project / FEATURE / "reviews"
    reviews.mkdir()
    (reviews / "01-1.md").write_text("Status: clean\n")
    assert advance(project, "demo", "01", factory_root=fake_factory).ok
    assert any("01-1.md" in line and "clean" in line for line in journal(project))


def test_critere_2_les_commandes_ne_modifient_aucune_ligne(
    project: Path, fake_factory: Path
) -> None:
    (project / JOURNAL).write_text("# Journal\n\n- ancienne ligne\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "journal")
    next_step(project, "demo", factory_root=fake_factory)
    assert not advance(project, "demo", "01", factory_root=fake_factory).ok
    assert (project / JOURNAL).read_text().startswith("# Journal\n\n- ancienne ligne\n")


def test_critere_2_un_agent_qui_reecrit_le_journal_est_refuse(
    project: Path, fake_factory: Path
) -> None:
    (project / JOURNAL).write_text("# Journal\n\n- ancienne ligne\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "journal")
    next_step(project, "demo", factory_root=fake_factory)
    (project / JOURNAL).write_text("# Journal\n\n- ligne réécrite\n")
    (project / "tests" / "test_calc.py").write_text(HONEST_TEST)
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok
    assert any("ajout seul" in reason for reason in result.reasons)


def test_critere_3_log_ajoute_une_note_avec_outil_et_modele(project: Path) -> None:
    args = ["log", "choix de SQLite", "--tool", "codex", "--model", "gpt-5", "--project"]
    assert main([*args, str(project)]) == 0
    (line,) = journal(project)
    assert "codex/gpt-5" in line and "choix de SQLite" in line


def test_critere_4_sans_outil_ni_modele_la_ligne_dit_inconnu(project: Path) -> None:
    assert main(["log", "une note", "--project", str(project)]) == 0
    (line,) = journal(project)
    assert "inconnu/inconnu" in line
