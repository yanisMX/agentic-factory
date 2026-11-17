"""Suivi du ticket 11 — lanceur de la CLI généré par install."""

from __future__ import annotations

import os
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from factory.install import install

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def testing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FACTORY_TESTING", "1")


def test_le_lanceur_de_la_cli_fonctionne_depuis_un_autre_dossier(tmp_path: Path) -> None:
    home = tmp_path / "home"
    install(home, now=datetime(2026, 11, 17))
    launcher = home / ".claude" / "agentic-factory-bin" / "factory"
    assert os.access(launcher, os.X_OK)
    elsewhere = tmp_path / "projet"
    elsewhere.mkdir()
    result = subprocess.run(
        [str(launcher), "--version"], cwd=elsewhere, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "agentic-factory 0.1.0"


def test_le_lanceur_de_la_cli_est_idempotent(tmp_path: Path) -> None:
    home = tmp_path / "home"
    install(home, now=datetime(2026, 11, 17))
    report = install(home, now=datetime(2026, 11, 18))
    assert all(action.kind == "unchanged" for action in report.actions)
