"""v2, ticket 07 : phase maquette avant les tickets, pour une spec `Interface: web`."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.next_step import Step, Stop, next_step

FEATURE = Path("docs/features/demo")
DIRECTION = (
    "## Direction visuelle\n"
    "- Produit : un carnet de recettes\n"
    "- Caractère : chaleureux, sobre\n"
    "- Univers : cuisine familiale, papier\n"
    "- Moment fort : la fiche recette\n"
    "- Signature : un tampon manuscrit\n"
)


def spec(status: str = "draft", direction: bool = True) -> str:
    text = f"# Spec\n\nStatus: {status}\nProfile: light\nInterface: web\n\n"
    return text + (DIRECTION if direction else "## Solution\nUn site.\n")


@pytest.fixture
def project(make_project: ProjectFactory) -> Path:
    project = make_project(T("01", status="draft"))
    (project / FEATURE / "spec.md").write_text(spec())
    (project / "Makefile").write_text("lint:\n\t@true\ncheck:\n\t@true\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "spec")
    return project


def commit(project: Path, message: str) -> None:
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", message)


def build_mockup(project: Path, factory: Path) -> None:
    step = next_step(project, "demo", factory_root=factory)
    assert isinstance(step, Step) and step.phase == "mockup", step
    (project / "web").mkdir()
    (project / "web" / "App.tsx").write_text("export const App = () => null;\n")
    result = advance(project, "demo", "mockup", factory_root=factory)
    assert result.ok, result.reasons


def approve(project: Path) -> None:
    """Le « oui » de l'utilisateur : spec approuvée, tickets en ready."""
    (project / FEATURE / "spec.md").write_text(spec("approved"))
    (ticket,) = (project / FEATURE / "tickets").glob("01-*.md")
    ticket.write_text(ticket.read_text().replace("Status: draft", "Status: ready"))
    commit(project, "validation")


def test_critere_1_sans_direction_visuelle_next_refuse_et_nomme_la_section(
    project: Path, fake_factory: Path
) -> None:
    (project / FEATURE / "spec.md").write_text(spec(direction=False))
    commit(project, "spec sans direction")
    stop = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(stop, Stop) and "Direction visuelle" in stop.reason


def test_critere_1_une_direction_incomplete_est_refusee(project: Path, fake_factory: Path) -> None:
    short = spec().replace("- Signature : un tampon manuscrit\n", "")
    (project / FEATURE / "spec.md").write_text(short)
    commit(project, "direction incomplète")
    stop = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(stop, Stop) and "Direction visuelle" in stop.reason


def test_critere_2_apres_la_spec_next_demande_la_maquette(
    project: Path, fake_factory: Path
) -> None:
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step)
    assert (step.ticket, step.phase, step.agent) == ("mockup", "mockup", "factory-developer")
    assert step.then == "factory advance demo mockup"


def test_critere_3_maquette_faite_sans_validation_next_attend_l_utilisateur(
    project: Path, fake_factory: Path
) -> None:
    build_mockup(project, fake_factory)
    stop = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(stop, Stop) and "validation" in stop.reason


def test_critere_3_des_tickets_ready_sans_maquette_ne_demarrent_pas(
    project: Path, fake_factory: Path
) -> None:
    approve(project)
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step) and step.phase == "mockup"


def test_critere_3_spec_maquette_et_tickets_valides_ouvrent_les_tickets(
    project: Path, fake_factory: Path
) -> None:
    build_mockup(project, fake_factory)
    approve(project)
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step) and (step.ticket, step.phase) == ("01", "ready")
