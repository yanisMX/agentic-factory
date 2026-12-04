"""v2, ticket 14 : consignes multi-outils et agents v2."""

from __future__ import annotations

import re
from pathlib import Path

from factory.cli import main

ROOT = Path(__file__).resolve().parent.parent
AGENTS = ROOT / "agents"
RUN = ROOT / "skills" / "factory-run" / "SKILL.md"


def model(agent: str) -> str:
    text = (AGENTS / f"{agent}.md").read_text()
    match = re.search(r"^model:\s*(\S+)", text, re.M)
    assert match, agent
    return match.group(1)


def test_critere_1_agents_md_decrit_le_contrat_sans_claude_code(tmp_path: Path) -> None:
    project = tmp_path / "demo"
    project.mkdir()
    assert main(["init", "--site", "demo", "--project", str(project)]) == 0
    text = (project / "AGENTS.md").read_text()
    for command in ("factory claim", "factory next", "factory advance", "factory log"):
        assert command in text, command
    assert "factory shots" in text and "docs/journal.md" in text
    for tool_specific in ("Claude Code", "SendMessage", "subagent", ".claude/"):
        assert tool_specific not in text, tool_specific
    assert "AGENTS.md" in (project / "CLAUDE.md").read_text()


def test_critere_2_factory_run_limite_un_site_a_3_tickets_et_2_validations() -> None:
    text = RUN.read_text()
    assert "at most 3 tickets" in text
    assert "two human validations" in text
    assert "AGENTS.md" in text
    assert "decisions taken without the user" in text


def test_critere_3_modeles_et_consignes_du_developpeur_et_du_relecteur() -> None:
    assert model("factory-reviewer") == "opus"
    assert model("factory-developer") == "sonnet"
    for agent in ("factory-developer", "factory-reviewer"):
        text = (AGENTS / f"{agent}.md").read_text()
        for word in ("unslop", "WCAG AA", "shots/", "mockup"):
            assert word in text, (agent, word)
    reviewer = (AGENTS / "factory-reviewer.md").read_text()
    for section in ("## Code et sécurité", "## Interface", "## Accessibilité"):
        assert section in reviewer, section
