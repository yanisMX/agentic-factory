"""Ticket 14 — skill factory-run : orchestration et rétrospective."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "factory-run" / "SKILL.md"


def text() -> str:
    return SKILL.read_text()


def section(title: str) -> str:
    match = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", text(), re.M | re.S)
    assert match, title
    return match.group(1)


def test_le_skill_existe_avec_son_frontmatter() -> None:
    body = text()
    assert body.startswith("---\nname: factory-run\n")
    assert re.search(r"^description: .*\bUse when\b", body, re.M)


def test_la_boucle_suit_next_et_advance() -> None:
    loop = section("Loop")
    assert "factory next" in loop and "factory advance" in loop
    assert re.search(r"never (choose|pick)", loop, re.I)


def test_les_reviews_sont_recopiees_avant_advance() -> None:
    loop = section("Loop")
    assert "review file" in loop.lower()
    assert "verbatim" in loop.lower()


def test_un_resultat_partiel_n_est_pas_une_fin() -> None:
    assert re.search(r"partial", section("Loop"), re.I)


def test_arret_avant_toute_action_irreversible() -> None:
    stops = section("Stop and ask")
    for action in ("push", "merge", "deploy"):
        assert action in stops.lower(), action
    for state in ("blocked", "needs-input"):
        assert state in stops, state


def test_reprise_a_partir_de_l_etat() -> None:
    assert "state.json" in section("Resume")


def test_phases_de_fin_de_fonctionnalite() -> None:
    end = section("End of feature")
    for expected in ("final-security.md", "qa-report.md", "factory-integrator"):
        assert expected in end, expected


def test_design_skipped_sans_interface() -> None:
    assert "skipped" in section("Design")


def test_retrospective() -> None:
    retro = section("Retrospective")
    assert "factory stats" in retro
    assert re.search(r"at least (2|two)", retro, re.I)
    assert re.search(r"remov|retire", retro, re.I)
    assert re.search(r"apply the recommended proposals yourself", retro, re.I)
    assert re.search(r"ask first.*critical choice", retro, re.I | re.S)


def test_the_orchestrator_takes_recommended_choices_and_asks_only_for_critical_ones() -> None:
    stop = section("Stop and ask")
    assert re.search(r"decide, do not ask", stop, re.I)
    assert re.search(r"recommended answer.*take it", stop, re.I | re.S)
    assert re.search(r"only for a critical choice", stop, re.I)
    for critical in ("push", "merge", "deploy", "spec", "security"):
        assert critical in stop


def test_archify_pr_explique_la_branche_sans_rien_joindre() -> None:
    end = section("End of feature")
    assert "archify-pr" in end
    assert ".factory/archify-pr/<feature>/" in end
    assert "Never run `pr attach`" in end
