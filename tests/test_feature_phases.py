"""Ticket 19 — phases de fin de fonctionnalité : sécurité finale, acceptation, intégration."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git, write_ticket

from factory.advance import advance
from factory.next_step import Step, Stop, next_step

ROOT = Path(__file__).resolve().parent.parent
FEATURE = Path("docs/features/demo")
CLEAN = "# Sécurité finale\n\nStatus: clean\n\n## Sécurité\n- [minor] [hardening] en-têtes\n"
BLOCKING = "# Sécurité finale\n\nStatus: blocking\n\n## Sécurité\n- [blocking] [secrets] fuite\n"


def set_state(project: Path, **feature: object) -> None:
    tickets = {"01": {"phase": "done"}}
    data = {"feature": "demo", "tickets": tickets, **feature}
    (project / FEATURE / "state.json").write_text(json.dumps(data))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "état")


@pytest.fixture
def project(make_project: ProjectFactory) -> Path:
    project = make_project(T("01", status="done"))
    (project / "Makefile").write_text("check:\n\t@true\n")
    (project / "app.py").write_text("print('v1')\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "travail")
    return project


def step_of(project: Path, factory: Path) -> Step:
    step = next_step(project, "demo", factory_root=factory)
    assert isinstance(step, Step), step
    return step


def go(project: Path, factory: Path) -> tuple[bool, str]:
    result = advance(project, "demo", "final", factory_root=factory)
    return result.ok, " ".join(result.reasons)


def feature_phase(project: Path) -> object:
    path = project / FEATURE / "state.json"
    return json.loads(path.read_text()).get("feature_phase") if path.exists() else None


def write(project: Path, rel: str, text: str) -> None:
    path = project / FEATURE / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_tickets_termines_lancent_la_securite_finale(project: Path, fake_factory: Path) -> None:
    step = step_of(project, fake_factory)
    assert (step.ticket, step.phase, step.agent) == (
        "final",
        "final-security",
        "factory-security-reviewer",
    )
    assert step.then == "factory advance demo final"
    current = Path(git(project, "rev-parse", "--absolute-git-dir")) / "factory" / "current.json"
    assert json.loads(current.read_text())["agent"] == "factory-security-reviewer"


def test_le_hook_stop_accepte_le_security_reviewer_final(project: Path, fake_factory: Path) -> None:
    step_of(project, fake_factory)
    write(project, "reviews/final-security.md", CLEAN)
    payload = {
        "hook_event_name": "SubagentStop",
        "agent_type": "factory-security-reviewer",
        "cwd": str(project),
    }
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "factory.hook",
            "stop",
            "factory-security-reviewer",
            "--factory-root",
            str(fake_factory),
        ],
        cwd=ROOT,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_securite_finale_propre_passe_a_l_acceptation(project: Path, fake_factory: Path) -> None:
    step_of(project, fake_factory)
    write(project, "reviews/final-security.md", CLEAN)
    ok, reasons = go(project, fake_factory)
    assert ok, reasons
    assert feature_phase(project) == "acceptance"
    message = git(project, "log", "-1", "--format=%B")
    assert message.startswith("factory(final): final-security-1")
    assert "Factory-Ticket: final" in message
    assert "Factory-Agent: factory-security-reviewer" in message
    assert step_of(project, fake_factory).agent == "factory-acceptance-tester"


def test_fichier_attendu_absent_refuse_sans_transition(project: Path, fake_factory: Path) -> None:
    step_of(project, fake_factory)
    ok, reasons = go(project, fake_factory)
    assert not ok and "final-security.md" in reasons
    assert feature_phase(project) in (None, "final-security")


def test_agent_en_lecture_seule_qui_modifie_le_code_refuse(
    project: Path, fake_factory: Path
) -> None:
    step_of(project, fake_factory)
    write(project, "reviews/final-security.md", CLEAN)
    (project / "app.py").write_text("print('modifié')\n")
    ok, reasons = go(project, fake_factory)
    assert not ok and "app.py" in reasons


def test_securite_bloquante_attend_un_nouveau_ticket(project: Path, fake_factory: Path) -> None:
    step_of(project, fake_factory)
    write(project, "reviews/final-security.md", BLOCKING)
    ok, reasons = go(project, fake_factory)
    assert ok, reasons
    stop = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(stop, Stop) and "nouveau ticket" in stop.reason
    write_ticket(project / FEATURE, T("02", blocked_by="01"))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "ticket de correction")
    step = step_of(project, fake_factory)
    assert (step.ticket, step.agent) == ("02", "factory-test-writer")


def test_reprise_de_la_securite_finale_apres_le_ticket_ajoute(
    project: Path, fake_factory: Path
) -> None:
    write_ticket(project / FEATURE, T("02", status="done"))
    data = {
        "feature": "demo",
        "feature_phase": "needs-ticket",
        "final_cycles": 1,
        "tickets_at_block": 1,
        "tickets": {"01": {"phase": "done"}, "02": {"phase": "done"}},
    }
    (project / FEATURE / "state.json").write_text(json.dumps(data))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "ticket 02 terminé")
    step = step_of(project, fake_factory)
    assert step.phase == "final-security"
    write(project, "reviews/final-security-2.md", CLEAN)
    ok, reasons = go(project, fake_factory)
    assert ok, reasons
    assert "final-security-2" in git(project, "log", "-1", "--format=%s")


@pytest.mark.parametrize(("verdict", "phase"), [("pass", "integration"), ("fail", "needs-ticket")])
def test_acceptation(project: Path, fake_factory: Path, verdict: str, phase: str) -> None:
    set_state(project, feature_phase="acceptance", final_cycles=1)
    assert step_of(project, fake_factory).agent == "factory-acceptance-tester"
    write(project, "qa-report.md", f"# QA\n\nStatus: {verdict}\n")
    ok, reasons = go(project, fake_factory)
    assert ok, reasons
    assert feature_phase(project) == phase
    assert "qa-1" in git(project, "log", "-1", "--format=%s")


def test_integration_termine_la_fonctionnalite(project: Path, fake_factory: Path) -> None:
    # Ticket 23 : l'intégration exige un rapport « Status: ready ».
    set_state(project, feature_phase="integration", final_cycles=1, qa_cycles=1)
    assert step_of(project, fake_factory).agent == "factory-integrator"
    (project / "docs" / "architecture.md").write_text("# Architecture\n\n## Journal\n- demo\n")
    write(project, "integration-report.md", "# Intégration\n\nStatus: ready\n")
    ok, reasons = go(project, fake_factory)
    assert ok, reasons
    assert feature_phase(project) == "done"
    assert "integration" in git(project, "log", "-1", "--format=%s")
    stop = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(stop, Stop) and "terminé" in stop.reason and "merge" in stop.reason


def test_integrateur_qui_modifie_le_code_refuse(project: Path, fake_factory: Path) -> None:
    set_state(project, feature_phase="integration")
    step_of(project, fake_factory)
    (project / "app.py").write_text("print('modifié')\n")
    ok, reasons = go(project, fake_factory)
    assert not ok and "app.py" in reasons
