"""Ticket 54 — publication : README anglais, README français et licence MIT."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def read(rel: str) -> str:
    path = ROOT / rel
    assert path.is_file(), f"{rel} absent"
    return path.read_text(encoding="utf-8")


def test_licence_mit() -> None:
    text = read("LICENSE")
    assert text.startswith("MIT License") and "Copyright (c) 2026" in text


def test_readme_anglais_lie_le_reste() -> None:
    readme = read("README.md")
    assert "```mermaid" in readme
    for target in ("README.fr.md", "LICENSE", "docs/features/agentic-factory/essai/controle.md"):
        assert f"]({target})" in readme, target
    assert "Why" in readme and "Pourquoi" not in readme


@pytest.mark.parametrize(
    ("rel", "root_phrase"), [("README.md", "project root"), ("README.fr.md", "racine du projet")]
)
def test_les_deux_readme_expliquent_l_usage(rel: str, root_phrase: str) -> None:
    readme = read(rel)
    for expected in (
        "/factory-run",
        root_phrase,
        "install.sh",
        "factory init",
        "make check",
        "Profile: light",
    ):
        assert expected in readme, f"{rel} : {expected}"
