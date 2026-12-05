"""Leçon 3ed7cb : une maquette refusée à la validation se refait par la factory."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git
from test_v2_maquette import FEATURE, approve, build_mockup, commit, spec
from test_v2_maquette import project as project  # fixture partagée

from factory.advance import advance
from factory.cli import main
from factory.next_step import Step, Stop, next_step

RAISON = "trop chargée : l'utilisateur veut épuré, une colonne"


@pytest.fixture
def done(project: Path, fake_factory: Path) -> Path:
    """Maquette construite et commitée ; la spec attend la validation."""
    build_mockup(project, fake_factory)
    return project


def redo(project: Path, reason: str = RAISON) -> int:
    return main(["mockup", "redo", "demo", reason, "--project", str(project)])


def test_maquette_refusee_next_redonne_la_maquette(done: Path, fake_factory: Path) -> None:
    assert isinstance(next_step(done, "demo", factory_root=fake_factory), Stop)
    assert redo(done) == 0
    step = next_step(done, "demo", factory_root=fake_factory)
    assert isinstance(step, Step) and step.phase == "mockup", step


def test_la_maquette_refaite_avance_et_se_commite(done: Path, fake_factory: Path) -> None:
    assert redo(done) == 0
    (done / "web" / "App.tsx").write_text("export const App = () => 'v2';\n")
    result = advance(done, "demo", "mockup", factory_root=fake_factory)
    assert result.ok, result.reasons
    assert git(done, "status", "--porcelain") == ""


def test_la_raison_du_refus_est_au_journal(done: Path) -> None:
    assert redo(done) == 0
    assert RAISON in (done / "docs" / "journal.md").read_text()


def test_spec_approuvee_la_maquette_ne_se_rouvre_plus(
    done: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    approve(done)
    assert redo(done) == 1
    assert "approved" in capsys.readouterr().err


def test_sans_maquette_faite_rien_a_refaire(project: Path) -> None:
    assert redo(project) == 1


def test_une_raison_vide_est_refusee(done: Path, fake_factory: Path) -> None:
    assert redo(done, "  ") == 1
    assert isinstance(next_step(done, "demo", factory_root=fake_factory), Stop)


def test_sur_une_spec_sans_interface_web_rien_a_refaire(
    make_project: ProjectFactory,
) -> None:
    other = make_project(T("01", status="draft"))
    (other / FEATURE / "spec.md").write_text(spec().replace("Interface: web\n", ""))
    commit(other, "spec")
    assert redo(other) == 1
