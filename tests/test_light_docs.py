"""Ticket 53 — profil light : orchestration et documentation."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FILES = [
    "skills/factory-run/SKILL.md",
    "skills/pipeline/ARTIFACTS.md",
    "skills/to-spec/SKILL.md",
    "README.md",
]


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


@pytest.mark.parametrize("rel", FILES)
def test_chaque_fichier_nomme_le_profil(rel: str) -> None:
    assert "Profile: light" in read(rel)


@pytest.mark.parametrize("rel", ["skills/factory-run/SKILL.md", "skills/pipeline/ARTIFACTS.md"])
def test_la_revue_finale_est_nommee(rel: str) -> None:
    assert "final-review" in read(rel)


@pytest.mark.parametrize("rel", ["skills/factory-run/SKILL.md", "README.md"])
def test_init_light_est_nomme(rel: str) -> None:
    assert "init --light" in read(rel)


def test_la_skill_dit_quand_choisir_full() -> None:
    match = re.search(r"^## Light profile\n(.*?)(?=^## |\Z)", read(FILES[0]), re.M | re.S)
    assert match, "section « Light profile » absente"
    assert "`full`" in match.group(1)
