"""Ticket 49 — relecture de sécurité ciblée : Security boundary réservé aux vraies frontières."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FILES = ["agents/factory-architect.md", "skills/security-threat-model/SKILL.md"]


@pytest.mark.parametrize("path", FILES)
def test_la_regle_nomme_les_trois_cas_et_le_front(path: str) -> None:
    text = (ROOT / path).read_text(encoding="utf-8")
    for word in ("untrusted input", "authentication", "secrets", "front-end"):
        assert word in text, f"{path} ne nomme pas « {word} »"
    assert "Security boundary: no" in text
