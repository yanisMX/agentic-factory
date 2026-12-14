"""factory unblock et factory abandon : la décision humaine sur un ticket bloqué."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.cli import main
from factory.machine import AttemptFailed, Progress, ReviewRead, transition
from factory.next_step import Step, Stop, plan_step
from factory.state import load_state
from factory.tickets import load_tickets

FDIR = Path("docs/features/demo")


def _blocked(make_project: ProjectFactory, entry: dict[str, object], *more: T) -> Path:
    project = make_project(T("01", status="blocked"), *more)
    tickets = {"01": {"security_boundary": False, **entry}}
    (project / FDIR / "state.json").write_text(json.dumps({"feature": "demo", "tickets": tickets}))
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "bloqué")
    return project


def _phase(project: Path, num: str = "01") -> Progress:
    fdir = project / FDIR
    return load_state(fdir, load_tickets(fdir)).tickets[num].progress


def _status(project: Path, num: str = "01") -> str:
    return next(t.status for t in load_tickets(project / FDIR) if t.num == num)


ATTEMPTS = {
    "phase": "blocked",
    "attempts": 3,
    "blocked_reason": "attempts",
    "blocked_from": "review",
}
CYCLES = {"phase": "blocked", "review_cycles": 3, "blocked_reason": "review_cycles"}


# --- la machine retient la phase d'avant le blocage ---


def test_un_blocage_par_tentatives_retient_la_phase_d_avant() -> None:
    state = Progress("review", attempts=2)
    assert transition(state, AttemptFailed()).blocked_from == "review"


def test_un_blocage_par_cycles_reprend_par_la_correction() -> None:
    state = Progress("review", review_cycles=2)
    new = transition(state, ReviewRead("review", "blocking", targets_tests=True))
    assert (new.phase, new.blocked_from) == ("blocked", "tests-fix")


# --- unblock ---


def test_unblock_remet_le_ticket_dans_sa_phase_et_ecrit_la_decision(
    make_project: ProjectFactory,
) -> None:
    project = _blocked(make_project, ATTEMPTS)
    code = main(["unblock", "--project", str(project), "demo", "01", "Garde la borne à 5."])
    assert code == 0
    progress = _phase(project)
    assert (progress.phase, progress.attempts, progress.blocked_reason) == ("review", 0, None)
    assert _status(project) == "in-progress"
    decision = project / FDIR / "decisions" / "01-1.md"
    assert "Garde la borne à 5." in decision.read_text()
    assert "décision" in (project / "docs" / "journal.md").read_text()
    assert git(project, "status", "--porcelain") == ""


def test_unblock_apres_des_cycles_redonne_un_seul_cycle(make_project: ProjectFactory) -> None:
    project = _blocked(make_project, CYCLES)
    assert main(["unblock", "--project", str(project), "demo", "01", "Accepte le défaut."]) == 0
    progress = _phase(project)
    assert (progress.phase, progress.review_cycles) == ("code", 2)


def test_la_decision_entre_dans_le_brief_de_l_agent(make_project: ProjectFactory) -> None:
    project = _blocked(make_project, ATTEMPTS)
    main(["unblock", "--project", str(project), "demo", "01", "Garde la borne à 5."])
    step = plan_step(project, "demo")
    assert isinstance(step, Step)
    assert str(FDIR / "decisions" / "01-1.md") in step.read


def test_une_decision_qui_commence_par_un_tiret_reste_un_argument(
    make_project: ProjectFactory,
) -> None:
    project = _blocked(make_project, ATTEMPTS)
    argv = ["unblock", "--project", str(project), "--", "demo", "01", "--help ; rm -rf /"]
    assert main(argv) == 0
    assert "--help ; rm -rf /" in (project / FDIR / "decisions" / "01-1.md").read_text()


@pytest.mark.parametrize("decision", ["", "   "])
def test_unblock_refuse_une_decision_vide(make_project: ProjectFactory, decision: str) -> None:
    project = _blocked(make_project, ATTEMPTS)
    assert main(["unblock", "--project", str(project), "demo", "01", decision]) == 1
    assert _phase(project).phase == "blocked"


def test_unblock_refuse_un_ticket_non_bloque(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    assert main(["unblock", "--project", str(project), "demo", "01", "Décision."]) == 1


def test_unblock_d_un_ancien_blocage_sans_phase_retenue_reprend_au_code(
    make_project: ProjectFactory,
) -> None:
    entry = {k: v for k, v in ATTEMPTS.items() if k != "blocked_from"}
    project = _blocked(make_project, entry)
    assert main(["unblock", "--project", str(project), "demo", "01", "Reprends."]) == 0
    assert _phase(project).phase == "code"


# --- abandon ---


def test_abandon_ferme_le_ticket_et_la_fonctionnalite_continue(
    make_project: ProjectFactory,
) -> None:
    project = _blocked(make_project, ATTEMPTS, T("02", blocked_by="None"))
    assert main(["abandon", "--project", str(project), "demo", "01", "Hors périmètre."]) == 0
    assert _phase(project).phase == "abandoned"
    assert _status(project) == "abandoned"
    assert "abandon" in (project / "docs" / "journal.md").read_text()
    assert git(project, "status", "--porcelain") == ""
    step = plan_step(project, "demo")
    assert isinstance(step, Step) and step.ticket == "02"


def test_un_ticket_abandonne_ne_bloque_pas_la_phase_finale(make_project: ProjectFactory) -> None:
    project = _blocked(make_project, ATTEMPTS)
    main(["abandon", "--project", str(project), "demo", "01", "Hors périmètre."])
    step = plan_step(project, "demo")
    assert isinstance(step, Step) and step.ticket == "final"


def test_abandon_refuse_un_ticket_dont_un_autre_depend(make_project: ProjectFactory) -> None:
    project = _blocked(make_project, ATTEMPTS, T("02", blocked_by="01"))
    assert main(["abandon", "--project", str(project), "demo", "01", "Hors périmètre."]) == 1
    assert _phase(project).phase == "blocked"


def test_abandon_refuse_un_ticket_termine(make_project: ProjectFactory) -> None:
    project = make_project(T("01", status="done"))
    assert main(["abandon", "--project", str(project), "demo", "01", "Trop tard."]) == 1


def test_abandon_refuse_une_raison_vide(make_project: ProjectFactory) -> None:
    project = _blocked(make_project, ATTEMPTS)
    assert main(["abandon", "--project", str(project), "demo", "01", " "]) == 1


def test_sans_decision_un_ticket_bloque_arrete_toujours_la_boucle(
    make_project: ProjectFactory,
) -> None:
    project = _blocked(make_project, ATTEMPTS)
    step = plan_step(project, "demo")
    assert isinstance(step, Stop) and "unblock" in step.reason


def test_mockup_redo_accepte_un_motif_derriere_les_deux_tirets(
    make_project: ProjectFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(T("01"))
    seen: list[str] = []

    def redo(project: Path, fdir: Path, feature: str, reason: str) -> None:
        seen.append(reason)

    monkeypatch.setattr("factory.mockup.redo", redo)
    argv = ["mockup", "redo", "--project", str(project), "--", "demo", "-trop sombre ; rm"]
    assert main(argv) == 0
    assert seen == ["-trop sombre ; rm"]
