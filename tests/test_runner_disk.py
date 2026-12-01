"""Ticket 45 — l'usine ménage le disque."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from factory import runner

AGENTS = Path(__file__).resolve().parent.parent / "agents"
SHOW = (sys.executable, "-c", "import os; print(os.environ.get('PYTEST_ADDOPTS', ''))")


def test_le_garde_demande_a_pytest_d_effacer_ses_dossiers_temporaires(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    out = runner.run(tmp_path, *SHOW).output
    assert "-o tmp_path_retention_policy=none" in out


def test_une_valeur_de_l_utilisateur_est_gardee(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTEST_ADDOPTS", "-x")
    out = runner.run(tmp_path, *SHOW).output.strip()
    assert out.startswith("-x ")
    assert out.endswith("-o tmp_path_retention_policy=none")


@pytest.mark.parametrize(
    "agent", ["factory-developer", "factory-reviewer", "factory-security-reviewer"]
)
def test_les_agents_ne_copient_jamais_les_dependances(agent: str) -> None:
    text = (AGENTS / f"{agent}.md").read_text(encoding="utf-8")
    assert "lien symbolique" in text
    assert "node_modules" in text
