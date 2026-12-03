"""Ticket 13 — les six agents factory-*."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
AGENTS_DIR = ROOT / "agents"
GUARD = (
    "Agent du pipeline agentic-factory. À n'utiliser que lorsque l'orchestrateur le demande "
    "explicitement pour un ticket."
)
# nom → (modèle, maxTurns, skills préchargés, hook stop, lecture seule)
TABLE = {
    "factory-architect": ("opus", 40, {"codebase-design", "domain-modeling"}, False, False),
    "factory-developer": ("sonnet", 60, {"tdd", "ponytail"}, True, False),
    "factory-reviewer": ("opus", 30, set(), True, True),
    "factory-security-reviewer": ("opus", 30, {"security-threat-model"}, True, True),
    "factory-acceptance-tester": ("sonnet", 40, set(), True, True),
    "factory-integrator": ("sonnet", 40, {"ponytail-debt"}, False, False),
}


def split(name: str) -> tuple[str, str]:
    text = (AGENTS_DIR / f"{name}.md").read_text()
    assert text.startswith("---\n")
    end = text.index("\n---", 4)
    return text[4:end], text[end + 4 :]


def field(front: str, key: str) -> str | None:
    match = re.search(rf"^{re.escape(key)}:[ \t]*(.*)$", front, re.M)
    return match.group(1).strip() if match else None


def as_list(front: str, key: str) -> set[str]:
    value = field(front, key)
    if value is None:
        return set()
    if value:
        return {v.strip() for v in value.split(",") if v.strip()}
    block = re.search(rf"^{re.escape(key)}:\s*\n((?:\s+- .*\n)+)", front + "\n", re.M)
    return {line.strip()[2:].strip() for line in block.group(1).splitlines()} if block else set()


def test_les_six_agents_existent() -> None:
    assert sorted(p.stem for p in AGENTS_DIR.glob("*.md")) == sorted(TABLE)


def test_le_validateur_accepte_les_agents(tmp_path: Path) -> None:
    claude = tmp_path / ".claude"
    claude.mkdir()
    (claude / "skills").symlink_to(ROOT / "skills")
    (claude / "agents").symlink_to(AGENTS_DIR)
    validator = ROOT / "skills" / "authoring-skills" / "scripts" / "validate.py"
    result = subprocess.run(
        [sys.executable, str(validator)], cwd=tmp_path, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("name", sorted(TABLE))
def test_frontmatter_conforme_a_l_architecture(name: str) -> None:
    model, turns, skills, has_stop, read_only = TABLE[name]
    front, _ = split(name)
    assert field(front, "name") == name
    assert field(front, "model") == model
    assert field(front, "maxTurns") == str(turns)
    assert field(front, "omitClaudeMd") == "true"
    assert field(front, "memory") is None
    assert as_list(front, "skills") == skills
    description = field(front, "description") or ""
    assert description.startswith(GUARD)


@pytest.mark.parametrize("name", sorted(TABLE))
def test_outils_explicites_et_agent_retire(name: str) -> None:
    *_, read_only = TABLE[name]
    front, _ = split(name)
    tools = as_list(front, "tools")
    disallowed = as_list(front, "disallowedTools")
    assert tools, "liste d'outils explicite : aucun outil MCP hérité"
    assert "Agent" in disallowed and "Agent" not in tools
    if read_only:
        assert not tools & {"Write", "Edit", "NotebookEdit"}
        assert {"Write", "Edit", "NotebookEdit"} <= disallowed


@pytest.mark.parametrize("name", sorted(TABLE))
def test_hooks_stop_et_pre_bash(name: str) -> None:
    *_, has_stop, _ = TABLE[name]
    front, _ = split(name)
    launcher = '"$HOME/.claude/agentic-factory-bin/factory-hook"'
    assert f"{launcher} pre-bash {name}" in front
    assert "matcher: Bash" in front
    assert (f"{launcher} stop {name}" in front) == has_stop
    assert ("  Stop:" in front) == has_stop


@pytest.mark.parametrize("name", sorted(TABLE))
def test_consignes_communes(name: str) -> None:
    _, body = split(name)
    assert "ARTIFACTS.md" in body
    assert "## Report" in body
    assert "standards.md" in body
    assert re.search(r"never (run `?git )?commit", body, re.I)
    for project_specific in ("hetzner", "kanban", "fastapi", "agent-hetzner"):
        assert project_specific not in body.lower()


def test_developpeur_regression_architecture_et_deux_etapes() -> None:
    _, body = split("factory-developer")
    assert "regression test" in body.lower()
    assert "Changements d'architecture" in body
    assert "Never implement in this step" in body
    assert "resume" in body.lower()


def test_testeur_d_acceptation_non_regression() -> None:
    _, body = split("factory-acceptance-tester")
    assert "non-regression" in body.lower()
    assert "qa-report.md" in body


def test_integrateur_ci_architecture_et_smoke_test() -> None:
    _, body = split("factory-integrator")
    lowered = body.lower()
    assert "ci" in re.findall(r"\b\w+\b", lowered)
    assert "docs/architecture.md" in body
    assert "smoke test" in lowered
