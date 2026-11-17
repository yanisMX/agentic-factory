"""Ticket 22 — factory-run : arrêts justes, session à la racine, README."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = (ROOT / "skills" / "factory-run" / "SKILL.md").read_text()


def section(title: str) -> str:
    match = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", SKILL, re.M | re.S)
    assert match, title
    return match.group(1)


def test_les_defauts_mineurs_n_arretent_pas_la_boucle() -> None:
    stops = section("Stop and ask")
    assert re.search(r"do not stop", stops, re.I)
    assert "minor" in stops


def test_la_session_doit_etre_a_la_racine_du_projet() -> None:
    before = section("Before the first ticket")
    assert "git rev-parse --show-toplevel" in before


def test_la_fin_de_fonctionnalite_suit_advance_final() -> None:
    assert "factory advance <feature> final" in section("End of feature")


def test_le_readme_explique_l_usage() -> None:
    readme = (ROOT / "README.md").read_text()
    for expected in (
        "/factory-run",
        "racine du projet",
        "install.sh",
        "factory init",
        "make check",
    ):
        assert expected in readme, expected


def test_les_documents_de_plan_sont_commites_avant_la_boucle() -> None:
    # Ticket 24 : un design.md non commité ferait refuser le premier passage.
    assert "docs(<feature>): plan" in section("Design")
    assert "Inside the loop, never commit yourself" in SKILL
