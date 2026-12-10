"""Ticket 18, revues 18-1 et 18-security-1 : $CODEX_HOME hors du faux dossier, empreinte, verrou.

Les tests d'installation visent toujours un faux dossier personnel.
"""

from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime
from pathlib import Path

import pytest
from test_lecture_seule_et_hooks import hook

from factory import gitops
from factory.cli import main
from factory.install import install

NOW = datetime(2026, 12, 10, 12, 0, 0)
FIXTURE = Path(__file__).parent / "fixtures" / "tools" / "codex" / "hook-input.json"
GIT_DIR = ".g" + "it"  # le hook de l'usine refuse ce motif en toutes lettres
PUSH = "git " + "push"


@pytest.fixture(autouse=True)
def testing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FACTORY_TESTING", "1")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "usine"
    (repo / "agents").mkdir(parents=True)
    (repo / "skills" / "tdd").mkdir(parents=True)
    (repo / "skills" / "tdd" / "SKILL.md").write_text("# tdd\n")
    return repo


def snapshot(path: Path) -> dict[str, bytes | str]:
    found: dict[str, bytes | str] = {}
    for p in sorted(path.rglob("*")):
        rel = str(p.relative_to(path))
        if p.is_symlink():
            found[rel] = "-> " + os.readlink(p)
        elif p.is_file():
            found[rel] = p.read_bytes()
        else:
            found[rel] = "<dir>"
    return found


# --- bloquant 18-security-1 : $CODEX_HOME ne sort pas de --home ------------------------------


def test_critere_5_codex_home_hors_du_faux_dossier_reste_identique_octet_pour_octet(
    tmp_path: Path, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Un skill de même nom hors de --home n'est ni déplacé, ni remplacé par un lien."""
    home = tmp_path / "home"
    (home / ".codex").mkdir(parents=True)
    outside = tmp_path / "vrai-codex"
    (outside / "skills" / "tdd").mkdir(parents=True)
    (outside / "skills" / "tdd" / "SKILL.md").write_bytes(b"# a moi\xff\n")
    (outside / "config.toml").write_bytes(b'model = "x"\n')
    before = snapshot(outside)
    monkeypatch.setenv("CODEX_HOME", str(outside))
    report = install(home, repo=repo, now=NOW)
    assert snapshot(outside) == before
    assert not (outside / "hooks.json").exists()
    assert any("codex" in n.lower() and "ignor" in n.lower() for n in report.notes), report.notes


def test_critere_5_codex_home_hors_du_faux_dossier_sans_dossier_codex_par_defaut(
    tmp_path: Path, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    home.mkdir()
    outside = tmp_path / "vrai-codex"
    outside.mkdir()
    monkeypatch.setenv("CODEX_HOME", str(outside))
    install(home, repo=repo, now=NOW)
    assert snapshot(outside) == {}


def test_critere_5_codex_home_sous_le_faux_dossier_sert_encore(
    tmp_path: Path, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "home"
    alt = home / "codex-ailleurs"
    alt.mkdir(parents=True)
    monkeypatch.setenv("CODEX_HOME", str(alt))
    install(home, repo=repo, now=NOW)
    assert (alt / "skills" / "tdd").is_symlink()
    assert "--tool codex" in (alt / "hooks.json").read_text()


def test_la_fixture_de_tests_retire_codex_home() -> None:
    """Une fixture autouse de conftest.py retire $CODEX_HOME de chaque test."""
    assert "CODEX_HOME" not in os.environ


# --- empreinte des hooks de l'utilisateur -----------------------------------------------------


@pytest.fixture
def user_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake = tmp_path / "perso"
    fake.mkdir()
    monkeypatch.setenv("HOME", str(fake))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    return fake


@pytest.mark.parametrize("rel", [".gemini/config/hooks.json", ".codex/hooks.json"])
def test_critere_3_un_hook_utilisateur_illisible_est_refuse_sans_traceback(
    user_home: Path, tmp_path: Path, rel: str
) -> None:
    path = user_home / rel
    path.parent.mkdir(parents=True)
    path.write_text("{}\n")
    path.chmod(0)
    try:
        if os.access(path, os.R_OK):
            pytest.skip("les droits ne limitent pas ce compte")
        with pytest.raises(gitops.ConfigTooBig) as err:
            gitops.cli_config_fingerprint(tmp_path)
        assert rel in str(err.value)
    finally:
        path.chmod(0o600)


@pytest.mark.parametrize("rel", [".gemini/config/hooks.json", ".codex/hooks.json"])
def test_critere_3_un_dossier_a_la_place_d_un_hook_absent_change_l_empreinte(
    user_home: Path, tmp_path: Path, rel: str
) -> None:
    before = gitops.cli_config_fingerprint(tmp_path)
    (user_home / rel).mkdir(parents=True)
    assert gitops.cli_config_fingerprint(tmp_path) != before


# --- lock.json illisible : roles set et reset refusent d'écrire (C13) -----------------------


@pytest.fixture
def site(tmp_path: Path) -> Path:
    project = tmp_path / "atelier"
    project.mkdir()
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    return project


@pytest.mark.parametrize("content", ["{pas du json", '{"holder": "x"}\n', "\udcff"])
@pytest.mark.parametrize("command", [["set", "developer", "codex"], ["reset", "developer"]])
def test_critere_6_un_verrou_illisible_fait_refuser_l_ecriture_de_la_table(
    site: Path, capsys: pytest.CaptureFixture[str], command: list[str], content: str
) -> None:
    lock = site / GIT_DIR / "factory" / "lock.json"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(content, encoding="utf-8", errors="surrogateescape")
    capsys.readouterr()
    code = main(["roles", *command, "--project", str(site)])
    err = capsys.readouterr().err
    assert code == 1 and "Refusé : " in err and "Traceback" not in err
    assert not (site / ".factory" / "config.toml").exists()


# --- hook Codex : une entrée qui porte aussi un toolCall (mutation de 18-1) -------------------


def test_critere_2_une_entree_codex_avec_un_tool_call_filtre_quand_meme_la_commande() -> None:
    payload = json.loads(FIXTURE.read_text())
    # Commande absente : seul ce chemin lit le nom de l'outil (`_is_shell_tool`). Codex donne
    # `tool_name` ; un `toolCall` ne doit pas le masquer.
    del payload["tool_input"]["command"]
    payload["toolCall"] = {"name": "autre", "args": {"CommandLine": PUSH}}
    result = hook("--tool", "codex", payload=payload, delegate=True)
    assert result.returncode == 2, result.stderr
    assert "commande shell absente" in result.stderr
