"""Ticket 20 — la configuration des contrôles ne change pas après le commit rouge."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.next_step import next_step

FEATURE = Path("docs/features/demo")
PYPROJECT = '[project]\nname = "demo"\ndependencies = []\n\n[tool.ruff]\nline-length = 100\n'


def build(make_project: ProjectFactory, factory: Path, kind: str | None = None) -> Path:
    project = make_project(T("01", status="in-progress"))
    if kind:
        ticket = project / FEATURE / "tickets" / "01-ticket.md"
        ticket.write_text(
            ticket.read_text().replace(
                "Security boundary: no\n", f"Security boundary: no\nKind: {kind}\n"
            )
        )
    (project / "Makefile").write_text("check:\n\t@grep -q vert app.py\n")
    (project / "pyproject.toml").write_text(PYPROJECT)
    (project / ".gitleaks.toml").write_text("[extend]\nuseDefault = true\n")
    (project / ".github" / "workflows").mkdir(parents=True)
    (project / ".github" / "workflows" / "ci.yml").write_text("on: push\n")
    (project / "app.py").write_text("ETAT = 'rouge'\n")
    (project / FEATURE / "state.json").write_text(
        json.dumps({"feature": "demo", "tickets": {"01": {"phase": "code"}}})
    )
    git(project, "add", "-A")
    git(
        project,
        "commit",
        "-q",
        "-m",
        "factory(01): red\n\nFactory-Agent: factory-test-writer\nFactory-Ticket: 01\n"
        "Factory-Phase: red",
    )
    next_step(project, "demo", factory_root=factory)
    (project / "app.py").write_text("ETAT = 'vert'\n")
    return project


@pytest.fixture
def project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    return build(make_project, fake_factory)


def refusal(project: Path, factory: Path) -> str:
    result = advance(project, "demo", "01", factory_root=factory)
    assert not result.ok
    return " ".join(result.reasons)


def test_sans_changement_de_configuration_accepte(project: Path, fake_factory: Path) -> None:
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons


def test_section_d_outil_du_pyproject_modifiee_refusee(project: Path, fake_factory: Path) -> None:
    (project / "pyproject.toml").write_text(PYPROJECT + 'extend-exclude = ["tests"]\n')
    assert "pyproject.toml" in refusal(project, fake_factory)


@pytest.mark.parametrize(
    ("rel", "text"),
    [
        ("Makefile", "check:\n\t@true\n"),
        (".gitleaks.toml", "[extend]\nuseDefault = false\n"),
        (".github/workflows/ci.yml", "on: workflow_dispatch\n"),
    ],
)
def test_fichier_de_configuration_modifie_refuse(
    project: Path, fake_factory: Path, rel: str, text: str
) -> None:
    (project / rel).write_text(text)
    assert rel in refusal(project, fake_factory)


def test_nouveau_fichier_de_configuration_refuse(project: Path, fake_factory: Path) -> None:
    (project / "ruff.toml").write_text("line-length = 200\n")
    assert "ruff.toml" in refusal(project, fake_factory)


def test_dependance_d_execution_ajoutee_acceptee(project: Path, fake_factory: Path) -> None:
    (project / "pyproject.toml").write_text(
        PYPROJECT.replace("dependencies = []", 'dependencies = ["httpx"]')
    )
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons


def test_ticket_d_outillage_exempte(make_project: ProjectFactory, fake_factory: Path) -> None:
    project = build(make_project, fake_factory, kind="tooling")
    (project / "Makefile").write_text("check:\n\t@grep -q vert app.py\n\n# porte ajoutée\n")
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert result.ok, result.reasons
