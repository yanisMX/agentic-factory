"""v2, ticket 13 : mémoire Obsidian."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.cli import main
from factory.next_step import next_step

FEATURE = Path("docs/features/demo")
CLEAN = "Status: clean\n\n- [minor] nom\n"


@pytest.fixture(autouse=True)
def _isolated_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.delenv("FACTORY_VAULT", raising=False)


@pytest.fixture
def project(make_project: ProjectFactory) -> Path:
    project = make_project(T("01", status="done"))
    (project / FEATURE / "spec.md").write_text("# Spec\n\nProfile: light\n")
    (project / "Makefile").write_text("check:\n\t@true\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "travail")
    return project


def finish(project: Path, factory: Path) -> None:
    next_step(project, "demo", factory_root=factory)
    reviews = project / FEATURE / "reviews"
    reviews.mkdir()
    (reviews / "final-review.md").write_text(CLEAN)
    result = advance(project, "demo", "final", factory_root=factory)
    assert result.ok and result.phase == "done", result.reasons


def test_critere_3_une_commande_pose_le_coffre(tmp_path: Path, project: Path) -> None:
    vault = tmp_path / "coffre"
    assert main(["vault", "init", str(vault), "--project", str(project)]) == 0
    assert (vault / "Leçons.md").is_file()
    assert (vault / "Idées.md").is_file()
    note = (vault / "Projets" / f"{project.name}.md").read_text()
    assert "docs/journal.md" in note
    assert (vault / ".git").is_dir()
    assert main(["vault", "path"]) == 0


def test_critere_1_la_fin_ajoute_la_synthese_a_la_note_du_projet(
    tmp_path: Path, project: Path, fake_factory: Path
) -> None:
    vault = tmp_path / "coffre"
    assert main(["vault", "init", str(vault)]) == 0
    note = vault / "Projets" / f"{project.name}.md"
    assert not note.exists()
    finish(project, fake_factory)
    text = note.read_text()
    assert "### Synthèse : demo" in text and "- Livré" in text


def test_critere_2_sans_coffre_une_ligne_au_journal_sans_echec(
    project: Path, fake_factory: Path
) -> None:
    finish(project, fake_factory)
    journal = (project / "docs" / "journal.md").read_text()
    assert "coffre Obsidian non configuré" in journal
