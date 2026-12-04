"""Ticket 15 — factory init et gabarits de projet."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from conftest import git

from factory.init import init
from factory.next_step import Step, next_step
from factory.tickets import parse_ticket

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates"
PROJECT_SECTIONS = [
    "Vue d'ensemble",
    "Modules",
    "Invariants",
    "Flux",
    "Données",
    "Sécurité",
    "Tests",
    "Décisions",
    "Limites",
    "Journal",
]
FEATURE_SECTIONS = [
    "Plan",
    "Interfaces",
    "Seams",
    "Menaces",
    "Changements d'architecture",
    "Questions ouvertes",
]
TICKET_00 = Path("docs/features/socle/tickets/00-socle.md")
TICKET_01 = Path("docs/features/socle/tickets/01-documenter-existant.md")


def headings(path: Path) -> list[str]:
    return re.findall(r"^## (.+?)\s*$", path.read_text(), re.M)


def test_les_gabarits_ont_exactement_les_sections_convenues() -> None:
    for name in ("project-architecture.md", "feature-architecture.md"):
        assert (TEMPLATES / name).is_file(), name
    assert headings(TEMPLATES / "project-architecture.md") == PROJECT_SECTIONS
    feature = TEMPLATES / "feature-architecture.md"
    assert headings(feature) == FEATURE_SECTIONS
    assert "factory-skeleton" not in feature.read_text()  # v2, ticket 02 : plus de squelettes


def test_dossier_vide(tmp_path: Path) -> None:
    report = init(tmp_path)
    assert not report.existing_project
    assert headings(tmp_path / "docs" / "architecture.md") == PROJECT_SECTIONS
    assert (tmp_path / "docs" / "standards.md").is_file()
    assert (tmp_path / TICKET_00).is_file()
    assert not (tmp_path / TICKET_01).exists()
    assert str(TICKET_00) in report.created


def test_projet_existant(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("print('existant')\n")
    report = init(tmp_path)
    assert report.existing_project
    assert (tmp_path / TICKET_01).is_file()
    assert parse_ticket(tmp_path / TICKET_01).num == "01"


def test_un_fichier_existant_n_est_jamais_ecrase(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "architecture.md").write_text("mon architecture\n")
    report = init(tmp_path)
    assert (tmp_path / "docs" / "architecture.md").read_text() == "mon architecture\n"
    assert "docs/architecture.md" in report.skipped
    second = init(tmp_path)
    assert second.created == []


def test_aucun_claude_md(tmp_path: Path) -> None:
    init(tmp_path)
    assert not list(tmp_path.rglob("CLAUDE.md"))


def test_le_ticket_00_decrit_les_cinq_portes_sans_seuil(tmp_path: Path) -> None:
    init(tmp_path)
    ticket = parse_ticket(tmp_path / TICKET_00)
    assert (ticket.num, ticket.status, ticket.security_boundary) == ("00", "ready", False)
    text = (tmp_path / TICKET_00).read_text()
    for gate in ("ruff", "mypy", "import-linter", "pytest", "gitleaks"):
        assert gate in text, gate
    for command in ("make lint", "make test", "make check", "CI"):
        assert command in text, command
    assert "Pas de seuil de couverture" in text
    assert "fail-under" not in text


def test_le_projet_initialise_demarre_par_le_ticket_00(tmp_path: Path, fake_factory: Path) -> None:
    project = tmp_path / "projet"
    project.mkdir()
    git(project, "init", "-q", "-b", "main")
    git(project, "config", "user.email", "t@example.com")
    git(project, "config", "user.name", "T")
    init(project)
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "init")
    step = next_step(project, "socle", factory_root=fake_factory)
    assert isinstance(step, Step)
    assert (step.ticket, step.agent) == ("00", "factory-developer")
    lint = subprocess.run(["make", "lint"], cwd=project, capture_output=True, check=False)
    assert lint.returncode == 0


def test_cli_init(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "standards.md").write_text("mes règles\n")
    result = subprocess.run(
        [sys.executable, "-m", "factory", "init", "--project", str(tmp_path)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "docs/architecture.md" in result.stdout
    assert "docs/standards.md" in result.stdout and "existe déjà" in result.stdout
