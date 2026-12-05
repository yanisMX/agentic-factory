"""Skill brief : un contrat de projet, puis des QCM, à la place du grilling."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRIEF = ROOT / "skills" / "brief"


def test_le_skill_brief_existe_avec_son_contrat_et_ses_evals() -> None:
    skill = (BRIEF / "SKILL.md").read_text()
    assert skill.startswith("---\nname: brief\n")
    assert "AskUserQuestion" in skill and "(Recommandé)" in skill
    assert "mattpocock/skills (MIT), grilling" in skill
    assert (BRIEF / "EVALS.md").is_file()


def test_le_contrat_porte_les_champs_du_projet() -> None:
    contract = (BRIEF / "CONTRACT.md").read_text()
    for field in ("Site :", "Objectif :", "Critère de réussite :", "Thème :", "Visibilité :"):
        assert field in contract, field
    for component in ("Direction visuelle", "Acceptance Criteria", "web/pages.txt"):
        assert component in contract, component


def test_l_usine_passe_par_le_brief_avant_la_spec() -> None:
    run = (ROOT / "skills" / "factory-run" / "SKILL.md").read_text()
    assert "brief skill" in run
    contract = (ROOT / "skills" / "pipeline" / "ARTIFACTS.md").read_text()
    assert "brief" in contract.split("| 1 | Spec |", 1)[1].split("\n", 1)[0]


def test_sans_contrat_le_brief_propose_chaque_variable_en_qcm() -> None:
    skill = (BRIEF / "SKILL.md").read_text()
    assert "show the template" not in skill
    assert "every field is open" in skill
    contract = (BRIEF / "CONTRACT.md").read_text()
    assert "## Starting from nothing" in contract


def test_l_objectif_s_ecrit_a_la_main_jamais_en_qcm() -> None:
    skill = (BRIEF / "SKILL.md").read_text()
    assert "Objectif is the one field the user writes" in skill
    start = (BRIEF / "CONTRACT.md").read_text().split("## Starting from nothing", 1)[1]
    assert "the user writes it in their own words" in start
    assert "4 common kinds of site" not in start


def test_le_brief_pose_le_site_dans_son_propre_dossier() -> None:
    hand_over = (BRIEF / "SKILL.md").read_text().split("### 4. Hand over", 1)[1]
    assert "factory init --site <slug> --project ~/dev/<slug>" in hand_over
    assert "reopen Claude Code" in hand_over
    assert "Dossier" in (BRIEF / "CONTRACT.md").read_text()
