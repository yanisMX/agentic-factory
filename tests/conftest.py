"""Fixtures communes : projets Git temporaires avec une fonctionnalité et ses tickets."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True)
    return result.stdout.strip()


@dataclass(frozen=True)
class T:
    """Description compacte d'un ticket de test."""

    num: str
    status: str = "ready"
    blocked_by: str = "None"
    security: str = "no"


def write_ticket(feature_dir: Path, t: T) -> None:
    tickets = feature_dir / "tickets"
    tickets.mkdir(parents=True, exist_ok=True)
    (tickets / f"{t.num}-ticket.md").write_text(
        f"# {t.num}: Ticket {t.num}\n\n"
        f"Status: {t.status}\n"
        f"Blocked by: {t.blocked_by}\n"
        f"Spec stories: 1\n"
        f"Security boundary: {t.security}\n\n"
        "## What to build\nQuelque chose.\n"
    )


ProjectFactory = Callable[..., Path]


@pytest.fixture(autouse=True)
def _no_real_vault(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Aucun test n'écrit dans le coffre Obsidian réel de l'utilisateur (ticket v2-13)."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path_factory.mktemp("config")))
    monkeypatch.delenv("FACTORY_VAULT", raising=False)
    monkeypatch.delenv("CODEX_HOME", raising=False)  # 18-security-1


@pytest.fixture
def make_project(tmp_path: Path) -> ProjectFactory:
    def _make(*tickets: T, feature: str = "demo") -> Path:
        project = tmp_path / "projet"
        project.mkdir()
        git(project, "init", "-q", "-b", "main")
        git(project, "config", "user.email", "test@example.com")
        git(project, "config", "user.name", "Test")
        feature_dir = project / "docs" / "features" / feature
        feature_dir.mkdir(parents=True)
        (feature_dir / "spec.md").write_text("# Spec\n")
        (feature_dir / "architecture.md").write_text("# Architecture\n\n## Plan\n- `app.py`\n")
        for t in tickets:
            write_ticket(feature_dir, t)
        git(project, "add", "-A")
        git(project, "commit", "-q", "-m", "init")
        return project

    return _make


@pytest.fixture
def fake_factory(tmp_path: Path) -> Path:
    """Dépôt d'usine minimal, versionné et propre."""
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
def installed_claude(tmp_path: Path) -> Path:
    """.claude comme après factory install : skills du dépôt et skills de vendor.json (factices)."""
    root = Path(__file__).resolve().parent.parent
    claude = tmp_path / ".claude"
    skills = claude / "skills"
    skills.mkdir(parents=True)
    for skill in (root / "skills").iterdir():
        if skill.is_dir():
            (skills / skill.name).symlink_to(skill)
    for source in json.loads((root / "vendor.json").read_text()).values():
        for name in source["skills"]:
            (skills / name).mkdir()
            (skills / name / "SKILL.md").write_text(
                f"---\nname: {name}\ndescription: Skill tierce factice. Use when testing.\n---\n"
            )
    (claude / "agents").symlink_to(root / "agents")
    return claude
