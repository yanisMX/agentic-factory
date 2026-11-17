"""Ticket 03 — machine à états des tickets (pure)."""

from __future__ import annotations

import pytest

from factory.machine import (
    AttemptFailed,
    GuardPassed,
    InvalidTransition,
    Progress,
    ReviewRead,
    agent_for,
    transition,
)


def p(phase: str, **kw: object) -> Progress:
    return Progress(phase=phase, **kw)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("phase", "agent"),
    [
        ("ready", "factory-test-writer"),
        ("tests-fix", "factory-test-writer"),
        ("code", "factory-software-engineer"),
        ("review", "factory-reviewer"),
        ("security-review", "factory-security-reviewer"),
    ],
)
def test_agent_de_chaque_phase_active(phase: str, agent: str) -> None:
    assert agent_for(phase) == agent


@pytest.mark.parametrize("phase", ["draft", "done", "blocked"])
def test_aucun_agent_pour_une_phase_inactive(phase: str) -> None:
    assert agent_for(phase) is None


def test_rouge_valide_passe_au_code_et_remet_les_tentatives_a_zero() -> None:
    assert transition(p("ready", attempts=2), GuardPassed()) == p("code")


def test_correction_des_tests_validee_repasse_au_code() -> None:
    assert transition(p("tests-fix", review_cycles=1), GuardPassed()) == p("code", review_cycles=1)


def test_vert_valide_passe_en_review() -> None:
    assert transition(p("code"), GuardPassed()) == p("review")


def test_review_propre_sans_frontiere_de_securite_termine() -> None:
    assert transition(p("review"), ReviewRead("review", "clean", False)) == p("done")


def test_review_propre_avec_frontiere_de_securite_passe_en_revue_securite() -> None:
    state = p("review", security_boundary=True)
    expected = p("security-review", security_boundary=True)
    assert transition(state, ReviewRead("review", "clean", False)) == expected


def test_review_bloquante_sur_le_code_renvoie_au_code() -> None:
    assert transition(p("review"), ReviewRead("review", "blocking", False)) == p(
        "code", review_cycles=1
    )


def test_review_bloquante_sur_les_tests_renvoie_au_test_writer() -> None:
    assert transition(p("review"), ReviewRead("review", "blocking", True)) == p(
        "tests-fix", review_cycles=1
    )


def test_troisieme_review_bloquante_bloque_le_ticket() -> None:
    result = transition(p("review", review_cycles=2), ReviewRead("review", "blocking", False))
    assert result.phase == "blocked"
    assert result.review_cycles == 3
    assert result.blocked_reason == "review_cycles"


def test_revue_securite_propre_termine() -> None:
    state = p("security-review", security_boundary=True)
    assert transition(state, ReviewRead("security", "clean", False)).phase == "done"


def test_troisieme_revue_securite_bloquante_bloque_le_ticket() -> None:
    state = p("security-review", security_boundary=True, security_cycles=2)
    result = transition(state, ReviewRead("security", "blocking", False))
    assert (result.phase, result.blocked_reason) == ("blocked", "security_cycles")


def test_revue_securite_bloquante_renvoie_a_la_correction() -> None:
    state = p("security-review", security_boundary=True)
    result = transition(state, ReviewRead("security", "blocking", True))
    assert (result.phase, result.security_cycles) == ("tests-fix", 1)


def test_echec_de_passage_compte_une_tentative() -> None:
    assert transition(p("code"), AttemptFailed()) == p("code", attempts=1)


def test_troisieme_echec_de_passage_bloque_le_ticket() -> None:
    result = transition(p("code", attempts=2), AttemptFailed())
    assert (result.phase, result.attempts, result.blocked_reason) == ("blocked", 3, "attempts")


@pytest.mark.parametrize(
    ("phase", "event"),
    [
        ("code", ReviewRead("review", "clean", False)),
        ("review", GuardPassed()),
        ("review", ReviewRead("security", "clean", False)),
        ("security-review", ReviewRead("review", "clean", False)),
        ("done", GuardPassed()),
        ("blocked", GuardPassed()),
        ("draft", GuardPassed()),
        ("done", AttemptFailed()),
    ],
)
def test_transitions_impossibles_refusees(phase: str, event: object) -> None:
    with pytest.raises(InvalidTransition):
        transition(p(phase), event)  # type: ignore[arg-type]
