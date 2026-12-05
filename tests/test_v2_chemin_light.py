"""v2, ticket 05 : chemin light v2 — red, green, revue finale unique."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.machine import GuardPassed, Progress, next_feature_phase, transition
from factory.next_step import Step, Stop, next_step
from factory.state import load_state
from factory.tickets import load_tickets

FEATURE = Path("docs/features/demo")
CLEAN = "Status: clean\n\n- [minor] nom peu clair\n"
BLOCKING = "Status: blocking\n\n- [blocking] la route accepte un id négatif\n- [minor] détail\n"


@pytest.fixture
def project(make_project: ProjectFactory) -> Path:
    project = make_project(T("01", status="done"))
    (project / FEATURE / "spec.md").write_text("# Spec\n\nProfile: light\n")
    (project / "Makefile").write_text("check:\n\t@true\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "travail")
    return project


def review(project: Path, name: str, text: str) -> None:
    path = project / FEATURE / "reviews" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def run_final(project: Path, factory: Path, name: str, text: str) -> str:
    step = next_step(project, "demo", factory_root=factory)
    assert isinstance(step, Step) and step.phase == "final-review", step
    review(project, name, text)
    result = advance(project, "demo", "final", factory_root=factory)
    assert result.ok, result.reasons
    return result.phase


def finish_ticket(project: Path, num: str) -> None:
    """Simule un ticket de correction construit : phase done dans l'état et le ticket."""
    state_path = project / FEATURE / "state.json"
    state = json.loads(state_path.read_text())
    state["tickets"][num] = {"phase": "done", "security_boundary": False}
    state_path.write_text(json.dumps(state))
    (ticket,) = (project / FEATURE / "tickets").glob(f"{num}-*.md")
    ticket.write_text(ticket.read_text().replace("Status: ready", "Status: done"))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", f"ticket {num} construit")


def test_critere_1_light_un_ticket_va_de_ready_a_done_par_red_puis_green() -> None:
    red = transition(Progress("ready", light=True), GuardPassed())
    assert red.phase == "code"
    assert transition(red, GuardPassed()).phase == "done"


def test_critere_2_light_une_revue_finale_propre_termine(project: Path, fake_factory: Path) -> None:
    assert run_final(project, fake_factory, "final-review.md", CLEAN) == "done"


def test_critere_3_une_revue_bloquante_ecrit_le_ticket_de_correction(
    project: Path, fake_factory: Path
) -> None:
    run_final(project, fake_factory, "final-review.md", BLOCKING)
    tickets = {t.num: t for t in load_tickets(project / FEATURE)}
    assert tickets["02"].status == "ready"
    text = tickets["02"].path.read_text()
    assert "la route accepte un id négatif" in text and "détail" not in text
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step) and (step.ticket, step.agent) == ("02", "factory-developer")


def test_critere_3_une_2e_revue_bloquante_arrete_la_fonctionnalite(
    project: Path, fake_factory: Path
) -> None:
    run_final(project, fake_factory, "final-review.md", BLOCKING)
    finish_ticket(project, "02")
    run_final(project, fake_factory, "final-review-2.md", BLOCKING)
    stop = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(stop, Stop) and "décision humaine" in stop.reason
    assert len(load_tickets(project / FEATURE)) == 2


def test_critere_4_le_profil_full_garde_ses_phases() -> None:
    assert transition(Progress("code"), GuardPassed()).phase == "review"
    assert next_feature_phase("final-security", True) == "acceptance"
    assert next_feature_phase("acceptance", True) == "integration"
    assert next_feature_phase("integration", True) == "done"


def test_critere_5_un_state_json_v1_est_lu(make_project: ProjectFactory) -> None:
    project = make_project(T("01", status="in-progress"), T("02", status="done"))
    v1 = {
        "feature_phase": None,
        "final_cycles": 0,
        "tickets": {
            "01": {
                "phase": "review",
                "security_boundary": True,
                "review_cycles": 1,
                "security_cycles": 0,
                "attempts": 0,
                "red_commit": "abc1234",
                "last_commit": "def5678",
            },
            "02": {"phase": "done", "security_boundary": False},
        },
    }
    (project / FEATURE / "state.json").write_text(json.dumps(v1))
    state = load_state(project / FEATURE, load_tickets(project / FEATURE))
    assert state.tickets["01"].progress.phase == "review"
    assert state.tickets["01"].red_commit == "abc1234"


def test_critere_6_la_fin_ajoute_la_synthese_au_journal(project: Path, fake_factory: Path) -> None:
    run_final(project, fake_factory, "final-review.md", CLEAN)
    text = (project / "docs" / "journal.md").read_text()
    block = text[text.index("### Synthèse : demo") :].splitlines()[1:6]
    assert [line.split(" :")[0] for line in block] == [
        "- Livré",
        "- Décisions",
        "- Dette",
        "- Revues finales",
        "- Temps",
    ]
    assert "docs/journal.md" in git(project, "show", "--name-only", "--format=", "HEAD")
