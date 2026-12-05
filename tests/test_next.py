"""Ticket 03 — factory next : l'étape suivante d'une fonctionnalité."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from conftest import ProjectFactory, T, git

from factory.next_step import Step, Stop, next_step

ROOT = Path(__file__).resolve().parent.parent


def write_state(project: Path, tickets: dict[str, dict[str, object]]) -> None:
    path = project / "docs" / "features" / "demo" / "state.json"
    path.write_text(json.dumps({"feature": "demo", "tickets": tickets}))


def test_fonctionnalite_neuve_propose_le_test_writer_sur_le_premier_ticket(
    make_project: ProjectFactory,
) -> None:
    project = make_project(T("01"), T("02", blocked_by="01"))
    step = next_step(project, "demo")
    assert isinstance(step, Step)
    assert (step.agent, step.ticket, step.phase) == ("factory-developer", "01", "ready")


def test_un_ticket_bloque_par_un_ticket_non_termine_n_est_pas_propose(
    make_project: ProjectFactory,
) -> None:
    project = make_project(T("01", status="draft"), T("02", blocked_by="01"))
    assert isinstance(next_step(project, "demo"), Stop)


def test_un_ticket_dont_les_bloquants_sont_termines_est_propose(
    make_project: ProjectFactory,
) -> None:
    project = make_project(T("01", status="done"), T("02", blocked_by="01"))
    step = next_step(project, "demo")
    assert isinstance(step, Step) and step.ticket == "02"


def test_le_ticket_en_cours_passe_avant_un_nouveau_ticket(make_project: ProjectFactory) -> None:
    project = make_project(T("01"), T("02", status="in-progress"))
    write_state(project, {"02": {"phase": "review"}})
    step = next_step(project, "demo")
    assert isinstance(step, Step)
    assert (step.agent, step.ticket, step.phase) == ("factory-reviewer", "02", "review")


def test_le_brief_ne_contient_que_des_chemins_et_la_commande_suivante(
    make_project: ProjectFactory,
) -> None:
    project = make_project(T("01", status="in-progress"))
    write_state(project, {"01": {"phase": "code", "red_commit": "abc1234"}})
    reviews = project / "docs" / "features" / "demo" / "reviews"
    reviews.mkdir()
    (reviews / "01-1.md").write_text("Status: blocking\n")
    step = next_step(project, "demo")
    assert isinstance(step, Step)
    base = "docs/features/demo"
    assert step.read == [
        f"{base}/spec.md",
        f"{base}/architecture.md",
        f"{base}/tickets/01-ticket.md",
        f"{base}/reviews/01-1.md",
    ]
    assert step.red_commit == "abc1234"
    assert step.then == "factory advance demo 01"


def test_tout_est_termine(make_project: ProjectFactory) -> None:
    # Ticket 19 : la fonctionnalité n'est terminée qu'après sa phase d'intégration.
    project = make_project(T("01", status="done"))
    path = project / "docs" / "features" / "demo" / "state.json"
    path.write_text(
        json.dumps(
            {"feature": "demo", "feature_phase": "done", "tickets": {"01": {"phase": "done"}}}
        )
    )
    stop = next_step(project, "demo")
    assert isinstance(stop, Stop) and "terminé" in stop.reason


def test_un_ticket_bloque_arrete_la_fonctionnalite(make_project: ProjectFactory) -> None:
    project = make_project(T("01", status="blocked"), T("02"))
    stop = next_step(project, "demo")
    assert isinstance(stop, Stop) and "01" in stop.reason


def test_next_ecrit_le_pointeur_courant_hors_de_l_arbre_de_travail(
    make_project: ProjectFactory,
) -> None:
    project = make_project(T("01"))
    next_step(project, "demo")
    git_dir = Path(git(project, "rev-parse", "--absolute-git-dir"))
    current = json.loads((git_dir / "factory" / "current.json").read_text())
    assert current == {"feature": "demo", "ticket": "01", "agent": "factory-developer"}
    # v2, ticket 04 : next n'écrit dans l'arbre que sa ligne du journal du projet
    assert git(project, "status", "--porcelain") == "?? docs/journal.md"


def test_cli_next(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    result = subprocess.run(
        [sys.executable, "-m", "factory", "next", "demo", "--project", str(project)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "factory-developer" in result.stdout
    assert "factory advance demo 01" in result.stdout
