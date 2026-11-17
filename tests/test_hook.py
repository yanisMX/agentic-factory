"""Ticket 10 — adaptateur hook : modes stop et pre-bash."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.next_step import next_step

ROOT = Path(__file__).resolve().parent.parent
REVIEWER = "factory-reviewer"


@pytest.fixture
def project(make_project: ProjectFactory, fake_factory: Path) -> Path:
    project = make_project(T("01", status="in-progress"))
    state = project / "docs" / "features" / "demo" / "state.json"
    state.write_text('{"feature": "demo", "tickets": {"01": {"phase": "review"}}}')
    (project / "app").mkdir()
    (project / "app" / "main.py").write_text("print('v1')\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "travail")
    next_step(project, "demo", factory_root=fake_factory)
    return project


def hook(*args: str, payload: object) -> subprocess.CompletedProcess[str]:
    stdin = payload if isinstance(payload, str) else json.dumps(payload)
    return subprocess.run(
        [sys.executable, "-m", "factory.hook", *args],
        cwd=ROOT,
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )


def stop(
    project: Path, factory: Path, agent: str = REVIEWER, agent_type: str = REVIEWER
) -> subprocess.CompletedProcess[str]:
    payload = {
        "hook_event_name": "SubagentStop",
        "agent_type": agent_type,
        "agent_id": "a1",
        "session_id": "s1",
        "cwd": str(project / "app"),
        "stop_hook_active": False,
    }
    return hook("stop", agent, "--factory-root", str(factory), payload=payload)


def guard(project: Path, factory: Path) -> subprocess.CompletedProcess[str]:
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


def test_stop_accepte_un_passage_honnete(project: Path, fake_factory: Path) -> None:
    result = stop(project, fake_factory)
    assert result.returncode == 0, result.stderr
    assert guard(project, fake_factory).returncode == 0


def test_stop_rend_le_meme_verdict_que_guard(project: Path, fake_factory: Path) -> None:
    (project / "app" / "main.py").write_text("print('modifié')\n")
    result = stop(project, fake_factory)
    assert result.returncode == 2
    reasons = [
        line.strip("- ").strip()
        for line in guard(project, fake_factory).stdout.splitlines()
        if line.strip().startswith("- ")
    ]
    assert reasons
    for reason in reasons:
        assert reason in result.stderr


def test_stop_sans_passage_en_cours_refuse(project: Path, fake_factory: Path) -> None:
    current = Path(git(project, "rev-parse", "--absolute-git-dir")) / "factory" / "current.json"
    current.unlink()
    result = stop(project, fake_factory)
    assert result.returncode == 2
    assert "factory next" in result.stderr


def test_stop_d_un_autre_agent_que_celui_du_passage(project: Path, fake_factory: Path) -> None:
    result = stop(
        project,
        fake_factory,
        agent="factory-software-engineer",
        agent_type="factory-software-engineer",
    )
    assert result.returncode == 2
    assert "factory-reviewer" in result.stderr


def test_stop_avec_un_json_illisible_refuse() -> None:
    assert hook("stop", REVIEWER, payload="pas du json").returncode == 2


def bash(command: str) -> subprocess.CompletedProcess[str]:
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "cwd": "/tmp",
    }
    return hook("pre-bash", REVIEWER, payload=payload)


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m x",
        "git commit --amend --no-edit",
        "git reset --hard HEAD~1",
        "git stash",
        "git stash pop",
        "git checkout main",
        "git checkout -b ailleurs",
        "git switch main",
        "git rebase main",
        "git merge autre",
        "git push",
        "git cherry-pick abc123",
        "git update-ref HEAD abc123",
        "git -C . commit -m x",
        "git -c user.name=x commit -m x",
        "cd app && git commit -am x",
        "echo ok; git push origin main",
        "/usr/bin/git reset HEAD~1",
        "sh -c 'git commit -m x'",
        "cat .git/factory/snapshot.json",
        "echo {} > .git/factory/snapshot.json",
    ],
)
def test_pre_bash_refuse_les_commandes_interdites(command: str) -> None:
    result = bash(command)
    assert result.returncode == 2, command
    assert result.stderr.strip()


@pytest.mark.parametrize(
    "command",
    [
        "git status",
        "git diff HEAD",
        "git log --oneline -5",
        "git show HEAD:app.py",
        "git checkout -- app.py",
        "git restore app.py",
        "ls -la",
        "cat .gitignore",
        "uv run pytest -q",
    ],
)
def test_pre_bash_accepte_les_autres_commandes(command: str) -> None:
    result = bash(command)
    assert result.returncode == 0, (command, result.stderr)


def test_pre_bash_avec_un_json_illisible_refuse() -> None:
    assert hook("pre-bash", REVIEWER, payload="{").returncode == 2
