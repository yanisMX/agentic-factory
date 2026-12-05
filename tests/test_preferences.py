"""Préférences de l'utilisateur dans le coffre : écrites par les projets, lues par tous."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from factory.cli import main

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def coffre(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    vault = tmp_path / "coffre"
    assert main(["vault", "init", str(vault)]) == 0
    monkeypatch.setenv("FACTORY_VAULT", str(vault))
    return vault


@pytest.fixture
def site(tmp_path: Path) -> Path:
    project = tmp_path / "atelier"
    project.mkdir()
    return project


def prefs(capsys: pytest.CaptureFixture[str]) -> list[tuple[str, str]]:
    capsys.readouterr()
    assert main(["prefs"]) == 0
    return re.findall(r"^([0-9a-f]{6}) (.*)$", capsys.readouterr().out, re.M)


def test_une_preference_s_ecrit_datee_avec_sa_source(
    coffre: Path, site: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (coffre / "Préférences.md").is_file()
    assert main(["pref", "dépôt public\nsans | piège", "--project", str(site)]) == 0
    ((_, body),) = prefs(capsys)
    assert re.match(r"^\d{4}-\d{2}-\d{2} \[atelier\] dépôt public sans / piège$", body)


def test_un_choix_qui_evolue_barre_l_ancien_et_garde_l_historique(
    coffre: Path, site: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["pref", "thème clair", "--project", str(site)]) == 0
    ((old, _),) = prefs(capsys)
    assert main(["pref", "thème sombre", "--replaces", old, "--project", str(site)]) == 0
    ((new, body),) = prefs(capsys)
    assert "thème sombre" in body
    text = (coffre / "Préférences.md").read_text()
    assert re.search(rf"~~.*thème clair~~ → remplacée par {new}", text)


def test_remplacer_une_preference_inconnue_est_refuse(
    coffre: Path, site: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["pref", "x", "--replaces", "ffffff", "--project", str(site)]) == 1
    assert prefs(capsys) == []


def test_sans_coffre_la_preference_est_refusee(site: Path) -> None:
    assert main(["pref", "x", "--project", str(site)]) == 1


def test_les_consignes_ecrivent_et_lisent_les_preferences() -> None:
    brief = (ROOT / "skills" / "brief" / "SKILL.md").read_text()
    assert "factory prefs" in brief.split("### 2.", 1)[0]  # lues avant les QCM
    assert "factory pref " in brief.split("### 3.", 1)[1]  # écrites après le oui
    run = (ROOT / "skills" / "factory-run" / "SKILL.md").read_text()
    assert "factory pref " in run
    assert "factory prefs" in (ROOT / "templates" / "site" / "AGENTS.md.tmpl").read_text()
    assert "factory prefs" in (ROOT / "skills" / "learn" / "SKILL.md").read_text()
