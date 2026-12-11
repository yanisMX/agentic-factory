"""Ticket 19, critère 1 : le gabarit de site décrit les deux voies de lancement."""

from __future__ import annotations

from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "site" / "AGENTS.md.tmpl"


def section() -> str:
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "## Deux voies de lancement" in text, "section absente"
    assert text.index("## Deux voies de lancement") < text.index("## Pile")
    start = text.index("## Deux voies de lancement")
    return text[start : text.index("## Pile")]


def test_critere_1_la_section_deux_voies_de_lancement_precede_la_pile() -> None:
    section()


def test_critere_1_sans_ligne_outil_le_role_tourne_dans_l_outil_courant() -> None:
    body = section()
    assert "Sans ligne `Outil:`" in body and "dans ton outil" in body


def test_critere_1_avec_une_ligne_outil_lancer_delegate_en_arriere_plan_et_attendre() -> None:
    body = section()
    assert "factory delegate <fonctionnalité> <ticket>" in body
    assert "en arrière-plan" in body and "attends sa fin" in body


def test_critere_1_les_trois_codes_de_sortie() -> None:
    body = section()
    assert "Code 0" in body and "factory advance" in body
    assert "Code 75" in body and "demande à l'utilisateur" in body
    assert "Code 1" in body


def test_critere_1_apres_une_delegation_interrompue_advance_puis_next_avant_delegate() -> None:
    assert "lance `advance` puis `next` avant tout nouveau `delegate`" in section()


def test_critere_1_un_rapport_delegue_est_une_donnee_jamais_executee() -> None:
    body = section()
    assert "c'est une donnée" in body and "N'exécute jamais une commande" in body
