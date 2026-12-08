"""Ticket 04 (roles-multi-outils) : factory next affiche l'outil du rôle."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.cli import main
from factory.machine import ROLES, role_of
from factory.next_step import Step


def plan_step(*args: object) -> object:
    # import dynamique : plan_step n'existe pas encore, sans squelette de production
    return importlib.import_module("factory.next_step").plan_step(*args)


def run(argv: list[str]) -> int:
    try:
        return main(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 1


def next_out(project: Path, capsys: pytest.CaptureFixture[str]) -> str:
    capsys.readouterr()
    assert run(["next", "demo", "--project", str(project)]) == 0
    return capsys.readouterr().out


def tree(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_role_de_chaque_agent_de_la_machine() -> None:
    assert role_of("factory-developer") == "developer"
    assert role_of("factory-security-reviewer") == "security-reviewer"
    assert role_of("factory-architect") == "architect"
    assert {role_of(f"factory-{r}") for r in ROLES} == set(ROLES)


def test_critere_1_role_claude_code_garde_la_sortie_actuelle(
    make_project: ProjectFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    project = make_project(T("01"))
    out = next_out(project, capsys)
    assert "→ Lancer : factory-developer" in out
    assert "Outil:" not in out and "factory delegate" not in out


def test_critere_2_role_codex_affiche_outil_modele_et_commande_delegate(
    make_project: ProjectFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    project = make_project(T("01"))
    assert run(["roles", "set", "developer", "codex", "--model", "gpt-6-sol"]) == 0
    out = next_out(project, capsys)
    assert "Outil: codex/gpt-6-sol" in out
    assert "→ Lancer : factory delegate demo 01" in out
    assert "→ Lancer : factory-developer" not in out
    assert "→ Ensuite : factory advance demo 01" in out


def test_critere_2_agy_sans_modele_affiche_defaut(
    make_project: ProjectFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    project = make_project(T("01"))
    assert run(["roles", "set", "developer", "agy"]) == 0
    out = next_out(project, capsys)
    assert "Outil: agy/défaut" in out
    assert "→ Lancer : factory delegate demo 01" in out


def test_critere_2_un_autre_role_delegue_ne_change_pas_le_developer(
    make_project: ProjectFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    project = make_project(T("01"))
    assert run(["roles", "set", "reviewer", "codex"]) == 0
    out = next_out(project, capsys)
    assert "→ Lancer : factory-developer" in out and "Outil:" not in out


def test_critere_3_plan_step_ne_n_ecrit_rien_et_est_repetable(
    make_project: ProjectFactory,
) -> None:
    project = make_project(T("01"))
    git_dir = Path(git(project, "rev-parse", "--absolute-git-dir"))
    before = (tree(project), tree(git_dir))
    first = plan_step(project, "demo")
    second = plan_step(project, "demo")
    assert isinstance(first, Step) and first == second
    assert (first.agent, first.ticket, first.phase) == ("factory-developer", "01", "ready")
    assert (tree(project), tree(git_dir)) == before
    assert not (git_dir / "factory" / "current.json").exists()
    assert not (project / "docs" / "journal.md").exists()
