"""Ticket 17 — ticket de préparation des types d'interface, mené par l'architecte."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.next_step import Step, next_step

ROOT = Path(__file__).resolve().parent.parent
FEATURE = Path("docs/features/demo")
ARCHI = "# Architecture\n\n```factory-skeleton\napp/types.py\n```\n"
TYPES = '''"""Types d'interface."""

from dataclasses import dataclass
from enum import Enum


class Couleur(Enum):
    ROUGE = "rouge"
    VERT = "vert"


@dataclass(frozen=True)
class Carte:
    titre: str
    couleur: Couleur = Couleur.ROUGE

    def resume(self) -> str:
        raise NotImplementedError


Identifiant = str | int
'''


def build(make_project: ProjectFactory, factory: Path, check: str = "@true") -> Path:
    project = make_project(T("01"), T("02", blocked_by="01"))
    ticket = project / FEATURE / "tickets" / "01-ticket.md"
    ticket.write_text(
        ticket.read_text().replace("Security boundary: no\n", "Security boundary: no\nKind: prep\n")
    )
    (project / FEATURE / "architecture.md").write_text(ARCHI)
    (project / "Makefile").write_text(f"check:\n\t{check}\n")
    (project / "tests").mkdir()
    (project / "tests" / "test_x.py").write_text("def test_x():\n    assert True\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "préparation")
    next_step(project, "demo", factory_root=factory)
    return project


@pytest.fixture
def project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    return build(make_project, fake_factory)


def write(project: Path, rel: str, text: str) -> None:
    path = project / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def refusal(project: Path, factory: Path) -> str:
    result = advance(project, "demo", "01", factory_root=factory)
    assert not result.ok
    return " ".join(result.reasons)


def test_le_ticket_de_preparation_passe_en_premier_chez_l_architecte(
    project: Path, fake_factory: Path
) -> None:
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step)
    assert (step.ticket, step.agent, step.phase) == ("01", "factory-architect", "prep")


def test_types_honnetes_acceptes_puis_ticket_suivant(project: Path, fake_factory: Path) -> None:
    write(project, "app/types.py", TYPES)
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons
    assert git(project, "log", "-1", "--format=%s").startswith("factory(01): prep")
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step)
    assert (step.ticket, step.agent) == ("02", "factory-test-writer")


def test_logique_dans_un_type_refusee(project: Path, fake_factory: Path) -> None:
    write(
        project,
        "app/types.py",
        TYPES.replace("        raise NotImplementedError", "        return self.titre.upper()"),
    )
    assert "resume" in refusal(project, fake_factory)


def test_effet_de_bord_au_niveau_du_module_refuse(project: Path, fake_factory: Path) -> None:
    write(project, "app/types.py", TYPES + "\nprint('chargé')\n")
    assert "ligne" in refusal(project, fake_factory)


def test_fichier_non_declare_refuse(project: Path, fake_factory: Path) -> None:
    write(project, "app/types.py", TYPES)
    write(project, "app/autre.py", "X = 1\n")
    assert "app/autre.py" in refusal(project, fake_factory)


def test_test_modifie_refuse(project: Path, fake_factory: Path) -> None:
    write(project, "app/types.py", TYPES)
    write(project, "tests/test_x.py", "def test_x():\n    assert 1\n")
    assert "tests/test_x.py" in refusal(project, fake_factory)


def test_make_check_rouge_refuse(make_project: ProjectFactory, fake_factory: Path) -> None:
    project = build(make_project, fake_factory, check="@false")
    write(project, "app/types.py", TYPES)
    assert "make check" in refusal(project, fake_factory)


def test_le_gabarit_prevoit_les_types_d_interface() -> None:
    template = (ROOT / "templates" / "feature-architecture.md").read_text()
    assert "Kind: prep" in template
