"""Boucle des leçons : chaque site écrit ses leçons au coffre, l'usine les traite (/learn)."""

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


def lesson(site: Path, constat: str, fix: str = "préciser le skill frontend") -> int:
    return main(["lesson", "accueil", constat, "--fix", fix, "--project", str(site)])


def open_lines(coffre: Path) -> list[str]:
    text = (coffre / "Leçons.md").read_text()
    return [line for line in text.splitlines() if line.startswith("- [ ] ")]


def test_une_lecon_devient_une_case_a_cocher_avec_sa_source(coffre: Path, site: Path) -> None:
    assert lesson(site, "la garde rouge a refusé 3 fois\n- [ ] faux | x") == 0
    (line,) = open_lines(coffre)
    assert re.match(r"^- \[ \] \d{4}-\d{2}-\d{2} \[atelier/accueil\] ", line)
    assert "la garde rouge a refusé 3 fois - [ ] faux / x" in line
    assert line.endswith("→ préciser le skill frontend")


def test_sans_coffre_la_lecon_est_refusee_et_dit_comment_le_poser(
    site: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert lesson(site, "constat") == 1
    assert "factory vault init" in capsys.readouterr().err


def test_l_usine_liste_les_lecons_ouvertes_puis_coche_celle_traitee(
    coffre: Path, site: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert lesson(site, "premier constat") == 0
    assert lesson(site, "second constat") == 0
    capsys.readouterr()
    assert main(["lessons"]) == 0
    listed = capsys.readouterr().out
    ids = re.findall(r"^([0-9a-f]{6}) ", listed, re.M)
    assert len(ids) == 2 and "premier constat" in listed
    assert main(["lessons", "done", ids[0], "abc1234"]) == 0
    text = (coffre / "Leçons.md").read_text()
    assert "- [x] " in text and text.count("- [ ] ") == 1
    assert "→ préciser le skill frontend — réglé par abc1234" in text
    capsys.readouterr()
    assert main(["lessons"]) == 0
    assert ids[0] not in capsys.readouterr().out


@pytest.mark.parametrize(("ident", "sha"), [("ffffff", "abc1234"), ("ID", "pas-un-sha")])
def test_cocher_une_lecon_inconnue_ou_sans_commit_est_refuse(
    coffre: Path, site: Path, ident: str, sha: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert lesson(site, "constat") == 0
    capsys.readouterr()
    main(["lessons"])
    real = re.findall(r"^([0-9a-f]{6}) ", capsys.readouterr().out, re.M)[0]
    assert main(["lessons", "done", real if ident == "ID" else ident, sha]) == 1
    assert len(open_lines(coffre)) == 1


def test_les_consignes_ferment_la_boucle() -> None:
    run = (ROOT / "skills" / "factory-run" / "SKILL.md").read_text()
    site_path = run.split("## Site path", 1)[1].split("\n## ", 1)[0]
    assert "factory lesson" in site_path and "factory stats" in site_path
    assert "factory lesson" in (ROOT / "templates" / "site" / "AGENTS.md.tmpl").read_text()
    learn = (ROOT / "skills" / "learn" / "SKILL.md").read_text()
    assert learn.startswith("---\nname: learn\n")
    assert "factory lessons done" in learn
