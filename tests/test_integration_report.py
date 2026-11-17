"""Ticket 23 — le verdict de l'intégrateur est lu par advance."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git, write_ticket

from factory.advance import advance
from factory.next_step import Step, Stop, next_step

ROOT = Path(__file__).resolve().parent.parent
FEATURE = Path("docs/features/demo")


@pytest.fixture
def project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    project = make_project(T("01", status="done"))
    (project / "Makefile").write_text("check:\n\t@true\n")
    data = {
        "feature": "demo",
        "feature_phase": "integration",
        "final_cycles": 1,
        "qa_cycles": 1,
        "tickets": {"01": {"phase": "done"}},
    }
    (project / FEATURE / "state.json").write_text(json.dumps(data))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "prêt à intégrer")
    next_step(project, "demo", factory_root=fake_factory)
    return project


def report(project: Path, text: str, name: str = "integration-report.md") -> None:
    (project / FEATURE / name).write_text(text)


def go(project: Path, factory: Path) -> tuple[bool, str]:
    result = advance(project, "demo", "final", factory_root=factory)
    return result.ok, " ".join(result.reasons)


def phase(project: Path) -> object:
    return json.loads((project / FEATURE / "state.json").read_text()).get("feature_phase")


def test_rapport_absent_refuse(project: Path, fake_factory: Path) -> None:
    ok, reasons = go(project, fake_factory)
    assert not ok and "integration-report.md" in reasons
    assert phase(project) == "integration"


def test_rapport_ready_termine(project: Path, fake_factory: Path) -> None:
    report(project, "# Intégration\n\nStatus: ready\n")
    ok, reasons = go(project, fake_factory)
    assert ok, reasons
    assert phase(project) == "done"


def test_rapport_blocked_demande_un_ticket_puis_reprend(project: Path, fake_factory: Path) -> None:
    report(project, "# Intégration\n\nStatus: blocked\n\n- conflit avec main\n")
    ok, reasons = go(project, fake_factory)
    assert ok, reasons
    assert phase(project) == "needs-ticket"
    stop = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(stop, Stop) and "nouveau ticket" in stop.reason
    write_ticket(project / FEATURE, T("02", status="done"))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "ticket 02 terminé")
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step) and step.phase == "final-security"


@pytest.mark.parametrize("text", ["# Intégration\n", "# Intégration\n\nStatus: clean\n"])
def test_statut_invalide_refuse(project: Path, fake_factory: Path, text: str) -> None:
    report(project, text)
    ok, reasons = go(project, fake_factory)
    assert not ok and "Status" in reasons


def test_deuxieme_rapport_numerote(make_project: ProjectFactory, fake_factory: Path) -> None:
    project = make_project(T("01", status="done"))
    (project / "Makefile").write_text("check:\n\t@true\n")
    data = {
        "feature": "demo",
        "feature_phase": "integration",
        "integration_cycles": 1,
        "tickets": {"01": {"phase": "done"}},
    }
    (project / FEATURE / "state.json").write_text(json.dumps(data))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "deuxième intégration")
    next_step(project, "demo", factory_root=fake_factory)
    report(project, "# Intégration\n\nStatus: ready\n", "integration-report-2.md")
    ok, reasons = go(project, fake_factory)
    assert ok, reasons


def test_agent_skill_et_contrat_decrivent_le_rapport() -> None:
    for rel in (
        "agents/factory-integrator.md",
        "skills/factory-run/SKILL.md",
        "skills/pipeline/ARTIFACTS.md",
    ):
        assert "integration-report.md" in (ROOT / rel).read_text(), rel
    agent = (ROOT / "agents/factory-integrator.md").read_text()
    assert "Status: ready | blocked" in agent and "remote" in agent
