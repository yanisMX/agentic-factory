"""Ticket 30 : l'usage d'un passage se rattache après coup, sans déplacer HEAD."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.cli import main
from factory.hook import command_violations
from factory.stats import pass_stats
from factory.usage import record_usage

FACTORY = "factory-developer"


def _pass(
    project: Path, phase: str, ticket: str = "01", agent: str = FACTORY, extra: str = ""
) -> str:
    message = (
        f"factory({ticket}): {phase}\n\nFactory-Agent: {agent}\nFactory-Ticket: {ticket}\n"
        f"Factory-Phase: {phase}\nFactory-Feature: demo\n{extra}"
    )
    git(project, "commit", "-q", "--allow-empty", "-m", message)
    return git(project, "rev-parse", "HEAD")


def _notes(project: Path) -> str:
    return git(project, "for-each-ref", "refs/notes/factory", "--format=%(objectname)")


def test_the_usage_is_counted_like_the_one_of_advance(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    _pass(project, "red", extra="Factory-Tokens: 10\nFactory-Duration-Ms: 100\n")
    _pass(project, "green")
    assert record_usage(project, "demo", "01", 5, 50).ok
    row = pass_stats(project, "demo")[FACTORY]
    assert (row.tokens, row.duration_ms) == (15, 150)
    assert (row.unknown_tokens, row.unknown_duration) == (0, 0)


def test_a_single_value_leaves_the_other_unknown(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    _pass(project, "attempt-1")
    assert record_usage(project, "demo", "01", None, 50).ok
    row = pass_stats(project, "demo")[FACTORY]
    assert (row.duration_ms, row.unknown_duration, row.unknown_tokens) == (50, 0, 1)


def test_the_last_pass_of_the_ticket_gets_the_usage(make_project: ProjectFactory) -> None:
    project = make_project(T("01"), T("02"))
    _pass(project, "red")
    _pass(project, "review-1", agent="factory-reviewer")
    _pass(project, "tests-fix-1", agent="manuel")
    _pass(project, "red", ticket="02")
    assert record_usage(project, "demo", "01", 7, 70).ok
    stats = pass_stats(project, "demo")
    assert stats["factory-reviewer"].tokens == 7
    assert stats[FACTORY].tokens == 0
    assert stats["manuel"].tokens == 0


def test_head_and_the_working_tree_do_not_move(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    sha = _pass(project, "red")
    config = (project / ".git" / "config").read_text()
    assert record_usage(project, "demo", "01", 7, 70).ok
    assert git(project, "rev-parse", "HEAD") == sha
    assert git(project, "status", "--porcelain") == ""
    assert (project / ".git" / "config").read_text() == config


@pytest.mark.parametrize(("tokens", "duration"), [(None, None), (-1, 5), (5, -1), (True, 5)])
def test_an_invalid_usage_is_refused(
    make_project: ProjectFactory, tokens: int | None, duration: int | None
) -> None:
    project = make_project(T("01"))
    _pass(project, "red")
    result = record_usage(project, "demo", "01", tokens, duration)
    assert not result.ok and result.message
    assert _notes(project) == ""


def test_a_ticket_without_pass_is_refused(make_project: ProjectFactory) -> None:
    project = make_project(T("01"), T("02"))
    _pass(project, "red")
    result = record_usage(project, "demo", "02", 5, 50)
    assert not result.ok and "02" in result.message
    assert _notes(project) == ""


def test_a_second_usage_is_refused(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    _pass(project, "red")
    assert record_usage(project, "demo", "01", 5, 50).ok
    assert not record_usage(project, "demo", "01", 6, 60).ok
    assert pass_stats(project, "demo")[FACTORY].tokens == 5


def test_a_usage_already_written_by_advance_is_refused(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    _pass(project, "red", extra="Factory-Tokens: 10\n")
    assert not record_usage(project, "demo", "01", 6, 60).ok
    assert _notes(project) == ""


def test_the_command_line_records_the_usage(
    make_project: ProjectFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    project = make_project(T("01"))
    _pass(project, "red")
    args = ["usage", "demo", "01", "--tokens", "5", "--duration-ms", "50"]
    try:
        code = main([*args, "--project", str(project)])
    except SystemExit as exc:
        raise AssertionError(f"commande usage refusée : {exc}") from exc
    assert code == 0
    assert pass_stats(project, "demo")[FACTORY].duration_ms == 50
    assert main([*args, "--project", str(project)]) == 1
    assert "déjà" in capsys.readouterr().out


def test_an_agent_cannot_write_notes() -> None:
    assert command_violations("git notes --ref=factory add -m x HEAD")


def test_the_skill_records_the_usage_after_advance() -> None:
    root = Path(__file__).resolve().parent.parent
    skill = (root / "skills" / "factory-run" / "SKILL.md").read_text()
    assert "factory usage <feature> <ticket> --tokens" in skill
    assert "Wait for the agent's completion notification" not in skill


def test_a_note_cannot_change_the_phase_of_a_pass(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    sha = _pass(project, "attempt-1")
    note = "Factory-Phase: green\nFactory-Agent: manuel\nFactory-Tokens: 5\n"
    git(project, "notes", "--ref=refs/notes/factory", "add", "-m", note, sha)
    row = pass_stats(project, "demo")[FACTORY]
    assert (row.refused, row.tokens) == (1, 5)
