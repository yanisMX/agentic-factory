"""Ticket 29 — un seul agent développeur, repris après le commit rouge, et passages mesurés."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.install import install
from factory.next_step import Step, next_step
from factory.stats import pass_stats

ROOT = Path(__file__).resolve().parent.parent
FEATURE = Path("docs/features/demo")
DEV = "factory-developer"
ARCHI = "# Architecture\n\n- `app/calc.py`\n\n```factory-skeleton\napp/calc.py\n```\n"
SKELETON = "def mul(a: int, b: int) -> int:\n    raise NotImplementedError\n"
IMPLEMENTED = "def mul(a: int, b: int) -> int:\n    return a * b\n"
TEST = "from app.calc import mul\n\n\ndef test_mul():\n    assert mul(2, 3) == 6\n"


@pytest.fixture
def project(make_project: ProjectFactory) -> Path:
    project = make_project(T("01"))
    (project / FEATURE / "architecture.md").write_text(ARCHI)
    (project / "Makefile").write_text(
        f"lint:\n\t@true\ncheck:\n\t@{sys.executable} -m pytest -q -p no:cacheprovider\n"
    )
    (project / "pytest.ini").write_text("[pytest]\npythonpath = .\n")
    (project / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    (project / "app").mkdir()
    (project / "app" / "calc.py").write_text("")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "existant")
    return project


def _red(project: Path, factory: Path) -> None:
    (project / "app" / "calc.py").write_text(SKELETON)
    (project / "tests").mkdir()
    (project / "tests" / "test_calc.py").write_text(TEST)


def _commits(project: Path) -> int:
    return int(git(project, "rev-list", "--count", "HEAD"))


def test_a_whole_ticket_runs_with_the_single_developer(project: Path, fake_factory: Path) -> None:
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step)
    assert (step.agent, step.phase) == (DEV, "ready")
    _red(project, fake_factory)
    red = advance(project, "demo", "01", factory_root=fake_factory)
    assert red.ok, red.reasons
    assert "Factory-Agent: factory-developer" in git(project, "log", "-1", "--format=%B")
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step)
    assert (step.agent, step.phase) == (DEV, "code")
    assert step.red_commit == git(project, "rev-parse", "HEAD")
    (project / "app" / "calc.py").write_text(IMPLEMENTED)
    green = advance(project, "demo", "01", factory_root=fake_factory)
    assert green.ok, green.reasons
    assert git(project, "log", "-1", "--format=%s").startswith("factory(01): green")


def test_in_code_phase_the_developer_cannot_touch_the_red_tests(
    project: Path, fake_factory: Path
) -> None:
    next_step(project, "demo", factory_root=fake_factory)
    _red(project, fake_factory)
    assert advance(project, "demo", "01", factory_root=fake_factory).ok
    next_step(project, "demo", factory_root=fake_factory)
    (project / "app" / "calc.py").write_text(IMPLEMENTED)
    (project / "tests" / "test_calc.py").write_text(TEST.replace("== 6", "== 6 or True"))
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok, "test du commit rouge modifié accepté"
    assert "tests/test_calc.py" in " ".join(result.reasons)


def test_in_red_phase_the_developer_cannot_implement(project: Path, fake_factory: Path) -> None:
    next_step(project, "demo", factory_root=fake_factory)
    (project / "app" / "calc.py").write_text(IMPLEMENTED)
    (project / "tests").mkdir()
    (project / "tests" / "test_calc.py").write_text(TEST)
    result = advance(project, "demo", "01", factory_root=fake_factory)
    assert not result.ok, "implémentation acceptée en phase rouge"


def test_advance_records_tokens_and_duration(project: Path, fake_factory: Path) -> None:
    next_step(project, "demo", factory_root=fake_factory)
    _red(project, fake_factory)
    result = advance(
        project, "demo", "01", factory_root=fake_factory, tokens=5331, duration_ms=5457
    )
    assert result.ok, result.reasons
    message = git(project, "log", "-1", "--format=%B")
    assert "Factory-Tokens: 5331" in message, message
    assert "Factory-Duration-Ms: 5457" in message, message


@pytest.mark.parametrize(
    ("tokens", "duration"), [(-1, None), (None, -5), (True, None), ("12", None), (None, 1.5)]
)
def test_invalid_usage_is_refused_without_commit(
    project: Path, fake_factory: Path, tokens: object, duration: object
) -> None:
    next_step(project, "demo", factory_root=fake_factory)
    _red(project, fake_factory)
    before = _commits(project)
    result = advance(
        project,
        "demo",
        "01",
        factory_root=fake_factory,
        tokens=tokens,  # type: ignore[arg-type]
        duration_ms=duration,  # type: ignore[arg-type]
    )
    assert not result.ok, "usage invalide accepté"
    assert _commits(project) == before, "un commit a été créé malgré l'usage invalide"


def _cli(project: Path, factory: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    return subprocess.run(
        [sys.executable, "-m", "factory", *args, "--project", str(project)]
        + ["--factory-root", str(factory)] * (args[0] == "advance"),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_cli_advance_accepts_usage_and_refuses_garbage(project: Path, fake_factory: Path) -> None:
    next_step(project, "demo", factory_root=fake_factory)
    _red(project, fake_factory)
    before = _commits(project)
    bad = _cli(project, fake_factory, "advance", "demo", "01", "--tokens", "abc")
    assert bad.returncode != 0
    assert _commits(project) == before
    good = _cli(
        project, fake_factory, "advance", "demo", "01", "--tokens", "10", "--duration-ms", "20"
    )
    assert good.returncode == 0, good.stdout + good.stderr
    assert "Factory-Tokens: 10" in git(project, "log", "-1", "--format=%B")


def test_stats_total_passes_refusals_tokens_and_duration(project: Path, fake_factory: Path) -> None:
    next_step(project, "demo", factory_root=fake_factory)
    refused = advance(project, "demo", "01", factory_root=fake_factory, tokens=100)
    assert not refused.ok
    next_step(project, "demo", factory_root=fake_factory)
    _red(project, fake_factory)
    assert advance(project, "demo", "01", factory_root=fake_factory, tokens=300, duration_ms=40).ok
    stats = pass_stats(project, "demo")
    dev = stats[DEV]
    assert (dev.passes, dev.refused) == (2, 1)
    assert (dev.tokens, dev.duration_ms) == (400, 40)
    assert dev.unknown_tokens == 0
    assert dev.unknown_duration == 1, "un passage sans durée compte comme inconnu, pas comme 0"
    out = _cli(project, fake_factory, "stats", "demo")
    assert out.returncode == 0, out.stderr
    assert DEV in out.stdout and "400" in out.stdout, out.stdout


@pytest.fixture
def testing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FACTORY_TESTING", "1")


def test_install_removes_links_of_deleted_agents(tmp_path: Path, testing: None) -> None:
    repo = tmp_path / "usine"
    (repo / "agents").mkdir(parents=True)
    (repo / "agents" / f"{DEV}.md").write_text(f"---\nname: {DEV}\n---\n")
    (repo / "factory").mkdir()
    agents = tmp_path / "home" / ".claude" / "agents"
    agents.mkdir(parents=True)
    stale = agents / "factory-test-writer.md"
    stale.symlink_to(repo / "agents" / "factory-test-writer.md")
    mine = agents / "perso.md"
    mine.symlink_to(tmp_path / "ailleurs.md")
    dry = install(tmp_path / "home", repo=repo, dry_run=True)
    assert any(a.kind == "unlink" and a.target == stale for a in dry.actions), dry.actions
    assert stale.is_symlink(), "--dry-run a modifié le dossier"
    install(tmp_path / "home", repo=repo)
    assert not stale.is_symlink() and not stale.exists()
    assert mine.is_symlink(), "un lien qui ne vise pas l'usine a été retiré"


def test_factory_run_resumes_the_developer_after_the_red_commit() -> None:
    text = (ROOT / "skills" / "factory-run" / "SKILL.md").read_text()
    assert DEV in text
    assert "SendMessage" in text
    assert "neuf" in text or "fresh" in text
    for old in ("factory-test-writer", "factory-software-engineer"):
        assert old not in text, old
