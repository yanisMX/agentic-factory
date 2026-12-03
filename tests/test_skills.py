"""Ticket 12 — contrat, standards de l'usine et skill de sécurité."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
CONTRACT = SKILLS / "pipeline" / "ARTIFACTS.md"
STANDARDS = ROOT / "standards.md"
VALIDATOR = SKILLS / "authoring-skills" / "scripts" / "validate.py"
EXISTING = [
    "authoring-skills",
    "codebase-design",
    "domain-modeling",
    "grill-me",
    "grilling",
    "prototype",
    "tdd",
    "to-spec",
    "to-tickets",
    "writing-for-agents",
]
AGENTS = [
    "factory-architect",
    "factory-developer",
    "factory-reviewer",
    "factory-security-reviewer",
    "factory-acceptance-tester",
    "factory-integrator",
]


def test_le_validateur_accepte_chaque_skill(tmp_path: Path) -> None:
    claude = tmp_path / ".claude"
    claude.mkdir()
    (claude / "skills").symlink_to(SKILLS)
    if (ROOT / "agents").is_dir():
        (claude / "agents").symlink_to(ROOT / "agents")
    result = subprocess.run(
        [sys.executable, str(VALIDATOR)], cwd=tmp_path, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stdout
    assert "ERROR" not in result.stdout


@pytest.mark.parametrize("skill", [*EXISTING, "security-threat-model", "frontend"])
def test_chaque_skill_est_dans_le_depot(skill: str) -> None:
    assert (SKILLS / skill / "SKILL.md").is_file()


def test_les_licences_des_skills_reutilises() -> None:
    licence = (ROOT / "LICENSES" / "mattpocock-skills-MIT.txt").read_text()
    assert "MIT License" in licence
    for skill in ("to-spec", "to-tickets"):
        assert "mattpocock/skills (MIT)" in (SKILLS / skill / "SKILL.md").read_text()


def test_le_contrat_decrit_les_sept_phases_et_les_six_agents() -> None:
    text = CONTRACT.read_text()
    for phase in range(1, 8):
        assert re.search(rf"^\|\s*{phase}\s*\|", text, re.M), f"phase {phase}"
    for agent in AGENTS:
        assert agent in text, agent


def test_le_contrat_decrit_ticket_review_et_etat() -> None:
    text = CONTRACT.read_text()
    for expected in (
        "Security boundary: yes | no",
        "factory-skeleton",
        "state.json",
        "factory advance",
        "Factory-Agent:",
        "- [blocking|minor] [<category>]",
        "reviews/NN-<n>.md",
        "reviews/NN-security-<n>.md",
        "reviews/final-security.md",
        "factory_green_ok",
    ):
        assert expected in text, expected


def test_les_standards_font_moins_de_100_lignes() -> None:
    assert len(STANDARDS.read_text().splitlines()) < 100


def _rules(text: str) -> list[str]:
    return re.split(r"^### ", text, flags=re.M)[1:]


def test_chaque_regle_a_pourquoi_application_et_source() -> None:
    rules = _rules(STANDARDS.read_text())
    assert len(rules) >= 3
    for rule in rules:
        title = rule.splitlines()[0]
        assert re.search(r"\[(hard|soft)\]", title), title
        for field in ("**Pourquoi :**", "**Comment l'appliquer :**", "**Source :**"):
            assert field in rule, (title, field)


@pytest.mark.parametrize(
    "theme",
    ["test de régression d'abord", "Ne jamais affaiblir un test", "Pas de seuil de couverture"],
)
def test_les_regles_fondatrices_sont_presentes(theme: str) -> None:
    titles = [rule.splitlines()[0] for rule in _rules(STANDARDS.read_text())]
    assert any(theme.lower() in title.lower() for title in titles), theme


def test_le_skill_de_securite_definit_le_bloquant_et_le_non_bloquant() -> None:
    text = (SKILLS / "security-threat-model" / "SKILL.md").read_text()
    sections = re.findall(r"^## (.+)$", text, re.M)
    assert "Blocking" in sections
    assert "Non-blocking" in sections


@pytest.mark.parametrize("skill", ["ponytail", "ponytail-debt"])
def test_les_skills_ponytail_sont_dans_le_depot_avec_leur_licence(skill: str) -> None:
    licence = (ROOT / "LICENSES" / "ponytail-MIT.txt").read_text()
    assert "MIT License" in licence
    assert "DietrichGebert/ponytail (MIT)" in (SKILLS / skill / "SKILL.md").read_text()


@pytest.mark.parametrize(
    ("agent", "skill"),
    [("factory-developer", "ponytail"), ("factory-integrator", "ponytail-debt")],
)
def test_l_agent_precharge_la_skill_ponytail(agent: str, skill: str) -> None:
    text = (ROOT / "agents" / f"{agent}.md").read_text()
    frontmatter = text.split("---")[1]
    assert re.search(rf"^skills:\n(?:  - .+\n)*  - {skill}$", frontmatter, re.M), agent


def test_le_developpeur_fait_primer_tdd_sur_ponytail() -> None:
    text = (ROOT / "agents" / "factory-developer.md").read_text()
    assert re.search(r"^.*ponytail.*`tdd`.* wins.*$", text, re.M)
