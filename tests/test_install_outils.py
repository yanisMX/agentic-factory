"""Ticket 11 — factory install pour Codex et agy (toujours sur un faux dossier personnel)."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

import pytest

from factory.cli import main
from factory.install import install

NOW = datetime(2026, 12, 10, 12, 0, 0)
BYPASS = "--dangerously-bypass-hook-trust"


@pytest.fixture(autouse=True)
def testing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FACTORY_TESTING", "1")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "usine"
    (repo / "agents").mkdir(parents=True)
    (repo / "skills" / "factory-run").mkdir(parents=True)
    (repo / "skills" / "factory-run" / "SKILL.md").write_text("# run\n")
    (repo / "skills" / "tdd").mkdir()
    (repo / "skills" / "tdd" / "SKILL.md").write_text("# tdd\n")
    (repo / "pipeline").mkdir()
    (repo / "pipeline" / "ARTIFACTS.md").write_text("# contrat\n")
    return repo


@pytest.fixture
def home(tmp_path: Path) -> Path:
    return tmp_path / "home"


def with_tools(home: Path) -> dict[str, str]:
    """Faux .codex et .gemini avec identifiants et réglages ; rend leur contenu."""
    files = {
        ".codex/auth.json": '{"token": "secret-codex"}\n',
        ".codex/config.toml": 'model = "x"\n',
        ".codex/hooks.json": '{"hooks": {"perso": 1}}\n',
        ".gemini/antigravity-cli/settings.json": '{"permissions": {}}\n',
        ".gemini/antigravity-cli/oauth_creds.json": '{"token": "secret-agy"}\n',
    }
    for rel, text in files.items():
        (home / rel).parent.mkdir(parents=True, exist_ok=True)
        (home / rel).write_text(text)
    return files


def tree(path: Path) -> dict[str, str]:
    found = {}
    for p in sorted(path.rglob("*")):
        rel = str(p.relative_to(path))
        if p.is_symlink():
            found[rel] = "-> " + os.readlink(p)
        elif p.is_file():
            found[rel] = p.read_text()
        else:
            found[rel] = "<dir>"
    return found


def test_critere_1_les_skills_sont_lies_dans_codex_et_agy(home: Path, repo: Path) -> None:
    with_tools(home)
    install(home, repo=repo, now=NOW)
    for base in (home / ".codex" / "skills", home / ".gemini" / "config" / "skills"):
        for skill in ("factory-run", "tdd"):
            link = base / skill
            assert link.is_symlink(), link
            assert link.resolve() == (repo / "skills" / skill).resolve()


def test_critere_1_sans_ces_dossiers_rien_n_est_cree(home: Path, repo: Path) -> None:
    install(home, repo=repo, now=NOW)
    assert not (home / ".codex").exists()
    assert not (home / ".gemini").exists()


def test_critere_1_un_seul_outil_present_ne_cree_pas_l_autre(home: Path, repo: Path) -> None:
    (home / ".codex").mkdir(parents=True)
    install(home, repo=repo, now=NOW)
    assert (home / ".codex" / "skills" / "tdd").is_symlink()
    assert not (home / ".gemini").exists()


def test_critere_1_dry_run_n_ecrit_rien_dans_les_outils(home: Path, repo: Path) -> None:
    with_tools(home)
    before = tree(home)
    report = install(home, repo=repo, dry_run=True, now=NOW)
    assert tree(home) == before
    assert any(str(a.target).startswith(str(home / ".codex" / "skills")) for a in report.actions)
    assert any(str(a.target).startswith(str(home / ".gemini" / "config")) for a in report.actions)


def test_critere_2_identifiants_et_reglages_ne_changent_jamais(home: Path, repo: Path) -> None:
    files = with_tools(home)
    install(home, repo=repo, now=NOW)
    install(home, repo=repo, now=NOW)
    assert (home / ".codex" / "skills" / "tdd").is_symlink()  # l'installation a bien agi
    for rel, text in files.items():
        assert (home / rel).read_text() == text, rel


def test_critere_2_un_skill_prive_du_meme_nom_n_est_pas_ecrase(home: Path, repo: Path) -> None:
    with_tools(home)
    mine = home / ".codex" / "skills" / "tdd"
    mine.mkdir(parents=True)
    (mine / "SKILL.md").write_text("perso\n")
    install(home, repo=repo, now=NOW)
    # Soit l'élément reste en place, soit il est sauvegardé : jamais perdu.
    saved = [p for p in home.rglob("SKILL.md") if p.read_text() == "perso\n"]
    assert saved


def test_critere_3_hooks_json_absent_est_cree_avec_le_seul_hook_pre_bash(
    home: Path, repo: Path
) -> None:
    with_tools(home)
    install(home, repo=repo, now=NOW)
    doc = json.loads((home / ".gemini" / "config" / "hooks.json").read_text())
    pre = doc["hooks"]["PreToolUse"]
    assert len(pre) == 1
    text = json.dumps(pre)
    assert "pre-bash" in text and "--tool agy" in text
    assert "factory-hook" in text


def test_critere_3_hooks_json_present_et_different_n_est_pas_modifie(
    home: Path, repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with_tools(home)
    mine = home / ".gemini" / "config" / "hooks.json"
    mine.parent.mkdir(parents=True, exist_ok=True)
    mine.write_text('{"hooks": {"PreToolUse": []}}\n')
    capsys.readouterr()
    code = main(["install", "--home", str(home)])
    out = capsys.readouterr().out
    assert code == 0
    assert mine.read_text() == '{"hooks": {"PreToolUse": []}}\n'
    assert "PreToolUse" in out and "pre-bash" in out and "--tool agy" in out


def test_critere_3_hooks_json_de_l_usine_deja_pose_reste_identique(home: Path, repo: Path) -> None:
    with_tools(home)
    install(home, repo=repo, now=NOW)
    first = (home / ".gemini" / "config" / "hooks.json").read_text()
    install(home, repo=repo, now=NOW)
    assert (home / ".gemini" / "config" / "hooks.json").read_text() == first


def test_critere_3_dry_run_ne_cree_pas_hooks_json(home: Path, repo: Path) -> None:
    with_tools(home)
    install(home, repo=repo, dry_run=True, now=NOW)
    assert not (home / ".gemini" / "config" / "hooks.json").exists()


def test_critere_4_le_hook_codex_est_dans_un_fichier_propre_a_l_usine(
    home: Path, repo: Path
) -> None:
    files = with_tools(home)
    install(home, repo=repo, now=NOW)
    known = {Path(rel).name for rel in files if rel.startswith(".codex/")} | {"skills"}
    new = [p for p in (home / ".codex").iterdir() if p.name not in known]
    assert new, "aucun fichier de l'usine dans .codex"
    assert any("pre-bash" in p.read_text() and "--tool codex" in p.read_text() for p in new)
    assert (home / ".codex" / "hooks.json").read_text() == files[".codex/hooks.json"]


def test_critere_4_install_guide_l_approbation_sans_contournement(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with_tools(home)
    capsys.readouterr()
    assert main(["install", "--home", str(home)]) == 0
    captured = capsys.readouterr()
    out = captured.out + captured.err
    assert "approuv" in out.lower()
    assert BYPASS not in out


def test_critere_4_aucun_fichier_pose_ne_contient_le_contournement(home: Path, repo: Path) -> None:
    with_tools(home)
    install(home, repo=repo, now=NOW)
    for p in home.rglob("*"):
        if p.is_file() and not p.is_symlink():
            assert BYPASS not in p.read_text(), p


def test_critere_5_agents_skills_n_est_jamais_touche(home: Path, repo: Path) -> None:
    with_tools(home)
    shared = home / ".agents" / "skills" / "partage"
    shared.mkdir(parents=True)
    (shared / "SKILL.md").write_text("partagé\n")
    (home / ".agents" / ".skill-lock.json").write_text("{}\n")
    before = tree(home / ".agents")
    install(home, repo=repo, now=NOW)
    assert (home / ".codex" / "skills" / "tdd").is_symlink()  # l'installation a bien agi
    assert tree(home / ".agents") == before


def test_critere_5_agents_skills_absent_n_est_pas_cree(home: Path, repo: Path) -> None:
    with_tools(home)
    install(home, repo=repo, now=NOW)
    assert (home / ".gemini" / "config" / "skills" / "tdd").is_symlink()
    assert not (home / ".agents").exists()


def test_critere_4_le_hook_codex_est_dans_factory_config_toml(home: Path, repo: Path) -> None:
    with_tools(home)
    install(home, repo=repo, now=NOW)
    text = (home / ".codex" / "factory.config.toml").read_text()
    assert "pre-bash" in text and "--tool codex" in text


def test_critere_4_factory_config_toml_d_un_autre_contenu_n_est_pas_ecrase(
    home: Path, repo: Path
) -> None:
    with_tools(home)
    mine = home / ".codex" / "factory.config.toml"
    mine.write_text("# à moi\n")
    install(home, repo=repo, now=NOW)
    assert mine.read_text() == "# à moi\n"


@pytest.mark.parametrize("link_rel", [".codex/skills", ".gemini/config/skills", ".gemini/config"])
def test_critere_5_dossier_de_skills_lie_vers_agents_fait_sauter_l_outil(
    home: Path, repo: Path, link_rel: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """critère 5 : un lien vers ~/.agents/skills n'est jamais suivi ; ~/.agents reste identique."""
    with_tools(home)
    shared = home / ".agents" / "skills"
    (shared / "tdd").mkdir(parents=True)
    (shared / "tdd" / "SKILL.md").write_text("# à moi\n")
    (home / ".agents" / ".skill-lock.json").write_text("{}\n")
    link = home / link_rel
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.exists() or link.is_symlink():
        if link.is_dir() and not link.is_symlink():
            link.rmdir()
        else:
            link.unlink()
    link.symlink_to(shared if link_rel.endswith("skills") else home / ".agents")
    before = tree(home / ".agents")
    assert main(["install", "--home", str(home)]) == 0
    assert tree(home / ".agents") == before
    out = capsys.readouterr()
    assert out.out + out.err  # une note explique le saut
