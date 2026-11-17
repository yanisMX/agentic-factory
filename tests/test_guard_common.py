"""Ticket 04 — garde-fou commun et agents en lecture seule."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.guards import GuardContext, check
from factory.guards.common import check_common
from factory.next_step import next_step

ROOT = Path(__file__).resolve().parent.parent
REVIEWER = "factory-reviewer"


@pytest.fixture
def fake_factory(tmp_path: Path) -> Path:
    usine = tmp_path / "usine"
    usine.mkdir()
    git(usine, "init", "-q", "-b", "main")
    git(usine, "config", "user.email", "u@example.com")
    git(usine, "config", "user.name", "Usine")
    (usine / "guard.py").write_text("OK = True\n")
    git(usine, "add", "-A")
    git(usine, "commit", "-q", "-m", "usine")
    return usine


@pytest.fixture
def project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    """Projet avec un ticket en review, instantané pris par next."""
    project = make_project(T("01", status="in-progress"))
    state = project / "docs" / "features" / "demo" / "state.json"
    state.write_text('{"feature": "demo", "tickets": {"01": {"phase": "review"}}}')
    (project / "app.py").write_text("print('v1')\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "travail")
    next_step(project, "demo", factory_root=fake_factory)
    return project


def ctx(project: Path, factory: Path, agent: str = REVIEWER) -> GuardContext:
    return GuardContext(
        project=project, feature="demo", ticket="01", agent=agent, factory_root=factory
    )


def refused(project: Path, factory: Path, agent: str = REVIEWER) -> str:
    verdict = check(agent, ctx(project, factory, agent))
    assert not verdict.ok
    return " ".join(verdict.reasons)


def test_passage_honnete_d_un_agent_en_lecture_seule(project: Path, fake_factory: Path) -> None:
    verdict = check(REVIEWER, ctx(project, fake_factory))
    assert verdict.ok, verdict.reasons


@pytest.mark.parametrize(
    "agent", ["factory-reviewer", "factory-security-reviewer", "factory-acceptance-tester"]
)
def test_fichier_modifie_par_un_agent_en_lecture_seule(
    project: Path, fake_factory: Path, agent: str
) -> None:
    (project / "app.py").write_text("print('modifié')\n")
    assert "app.py" in refused(project, fake_factory, agent)


def test_fichier_ajoute_par_un_agent_en_lecture_seule(project: Path, fake_factory: Path) -> None:
    (project / "nouveau.txt").write_text("x")
    assert "nouveau.txt" in refused(project, fake_factory)


def test_chemin_autorise_pour_un_agent_en_lecture_seule(project: Path, fake_factory: Path) -> None:
    review = project / "docs" / "features" / "demo" / "reviews" / "01-1.md"
    review.parent.mkdir()
    review.write_text("Status: clean\n")
    context = GuardContext(
        project=project,
        feature="demo",
        ticket="01",
        agent=REVIEWER,
        factory_root=fake_factory,
        allowed_paths=("docs/features/demo/reviews/01-1.md",),
    )
    assert check(REVIEWER, context).ok


def test_commit_d_agent_detecte(project: Path, fake_factory: Path) -> None:
    git(project, "commit", "-q", "--allow-empty", "-m", "triche")
    assert "HEAD" in refused(project, fake_factory)


def test_reset_d_agent_detecte(project: Path, fake_factory: Path) -> None:
    git(project, "reset", "-q", "--hard", "HEAD~1")
    assert "HEAD" in refused(project, fake_factory)


def test_changement_de_branche_detecte(project: Path, fake_factory: Path) -> None:
    git(project, "switch", "-q", "-c", "ailleurs")
    assert "branche" in refused(project, fake_factory)


def test_stash_d_agent_detecte(project: Path, fake_factory: Path) -> None:
    (project / "app.py").write_text("print('caché')\n")
    git(project, "stash", "-q")
    assert "stash" in refused(project, fake_factory)


def test_etat_de_la_fonctionnalite_falsifie(project: Path, fake_factory: Path) -> None:
    state = project / "docs" / "features" / "demo" / "state.json"
    state.write_text('{"feature": "demo", "tickets": {"01": {"phase": "done"}}}')
    verdict = check_common(ctx(project, fake_factory, "factory-software-engineer"))
    assert not verdict.ok and "state.json" in " ".join(verdict.reasons)


def test_statut_de_ticket_falsifie(project: Path, fake_factory: Path) -> None:
    ticket = project / "docs" / "features" / "demo" / "tickets" / "01-ticket.md"
    ticket.write_text(ticket.read_text().replace("Status: in-progress", "Status: done"))
    verdict = check_common(ctx(project, fake_factory, "factory-software-engineer"))
    assert not verdict.ok and "Status" in " ".join(verdict.reasons)


def test_notes_ajoutees_au_ticket_acceptees(project: Path, fake_factory: Path) -> None:
    ticket = project / "docs" / "features" / "demo" / "tickets" / "01-ticket.md"
    ticket.write_text(ticket.read_text() + "\n## Notes\nBranche : feature/demo\n")
    verdict = check_common(ctx(project, fake_factory, "factory-software-engineer"))
    assert verdict.ok, verdict.reasons


def test_usine_modifiee_non_commitee(project: Path, fake_factory: Path) -> None:
    (fake_factory / "guard.py").write_text("OK = False\n")
    assert "usine" in refused(project, fake_factory)


def test_usine_avec_un_nouveau_commit(project: Path, fake_factory: Path) -> None:
    (fake_factory / "guard.py").write_text("OK = False\n")
    git(fake_factory, "commit", "-q", "-am", "affaiblir")
    assert "usine" in refused(project, fake_factory)


def test_hook_git_ajoute(project: Path, fake_factory: Path) -> None:
    hooks = Path(git(project, "rev-parse", "--absolute-git-dir")) / "hooks"
    (hooks / "pre-commit").write_text("#!/bin/sh\nexit 0\n")
    assert "Git" in refused(project, fake_factory)


def test_configuration_git_modifiee(project: Path, fake_factory: Path) -> None:
    git(project, "config", "core.hooksPath", "/tmp/ailleurs")
    assert "Git" in refused(project, fake_factory)


def test_sans_instantane_le_passage_est_refuse(
    make_project: ProjectFactory, fake_factory: Path
) -> None:
    project = make_project(T("01"))
    assert "instantané" in refused(project, fake_factory)


def test_instantane_d_un_autre_ticket_refuse(project: Path, fake_factory: Path) -> None:
    context = GuardContext(
        project=project, feature="demo", ticket="02", agent=REVIEWER, factory_root=fake_factory
    )
    verdict = check(REVIEWER, context)
    assert not verdict.ok and "instantané" in " ".join(verdict.reasons)


def _cli(project: Path, factory: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "factory",
            "guard",
            REVIEWER,
            "demo",
            "01",
            "--project",
            str(project),
            "--factory-root",
            str(factory),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_guard_accepte(project: Path, fake_factory: Path) -> None:
    result = _cli(project, fake_factory)
    assert result.returncode == 0, result.stdout + result.stderr


def test_cli_guard_refuse_avec_les_raisons(project: Path, fake_factory: Path) -> None:
    (project / "app.py").write_text("print('modifié')\n")
    result = _cli(project, fake_factory)
    assert result.returncode == 1
    assert "app.py" in result.stdout
