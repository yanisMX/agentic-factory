"""Ticket 18 — hook Codex par `~/.codex/hooks.json`, empreinte des hooks de l'utilisateur,
installation durcie, écriture de `roles set` par descripteur.

Seams : `factory install --home <faux dossier personnel>` ; CLI `next` puis `advance` avec un
hook utilisateur modifié ; `factory-hook pre-bash --tool codex` sur la fixture enregistrée.
Choix de nom (à confirmer en revue) : le champ d'adaptateur de la note 11-2 s'appelle
`hook_reads_tool_call` (booléen).
"""

from __future__ import annotations

import json
import os
import subprocess
import tomllib
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from test_adaptateurs_outil import spec

# `world` est la fixture du ticket 08 (ticket 01 en phase `code`, faux PATH)
from test_advance_passage_delegue import (  # noqa: F401
    advance_cli,
    implement,
    usine,
)
from test_advance_passage_delegue import world as t08_world  # noqa: F401
from test_delegate import Env, run
from test_lecture_seule_et_hooks import assert_attempt_only, hook, passage

from factory import gitops, lock, tools
from factory.cli import main
from factory.install import install

NOW = datetime(2026, 12, 10, 12, 0, 0)
FIXTURE = Path(__file__).parent / "fixtures" / "tools" / "codex" / "hook-input.json"
ARCHITECTURE = Path(__file__).parent.parent / "docs/features/roles-multi-outils/architecture.md"
GIT_DIR = ".g" + "it"  # le hook de l'usine refuse ce motif en toutes lettres


@pytest.fixture(autouse=True)
def testing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FACTORY_TESTING", "1")
    monkeypatch.delenv("CODEX_HOME", raising=False)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "usine"
    (repo / "agents").mkdir(parents=True)
    (repo / "skills" / "tdd").mkdir(parents=True)
    (repo / "skills" / "tdd" / "SKILL.md").write_text("# tdd\n")
    return repo


@pytest.fixture
def home(tmp_path: Path) -> Path:
    return tmp_path / "home"


@pytest.fixture
def world(request: pytest.FixtureRequest) -> Env:
    env: Env = request.getfixturevalue("t08_world")
    return env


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


def approval(notes: list[str]) -> list[str]:
    return [n for n in notes if "approuv" in n.lower()]


# --- critère 1 : le hook Codex vit dans ~/.codex/hooks.json ---------------------------------


def test_critere_1_hooks_json_absent_est_cree_au_format_claude_code(home: Path, repo: Path) -> None:
    (home / ".codex").mkdir(parents=True)
    install(home, repo=repo, now=NOW)
    doc = json.loads((home / ".codex" / "hooks.json").read_text())
    [block] = doc["hooks"]["PreToolUse"]
    assert block["matcher"] == "Bash"
    [entry] = block["hooks"]
    assert entry["type"] == "command"
    assert "factory-hook" in entry["command"]
    assert "pre-bash" in entry["command"] and "--tool codex" in entry["command"]


def test_critere_1_factory_config_toml_n_est_plus_ecrit(home: Path, repo: Path) -> None:
    (home / ".codex").mkdir(parents=True)
    install(home, repo=repo, now=NOW)
    assert not (home / ".codex" / "factory.config.toml").exists()


def test_critere_1_hooks_json_different_n_est_pas_modifie_et_le_bloc_est_affiche(
    home: Path, repo: Path
) -> None:
    mine = home / ".codex" / "hooks.json"
    mine.parent.mkdir(parents=True)
    mine.write_text('{"hooks": {"PreToolUse": []}}\n')
    report = install(home, repo=repo, now=NOW)
    assert mine.read_text() == '{"hooks": {"PreToolUse": []}}\n'
    notes = "\n".join(report.notes)
    assert str(mine) in notes
    assert "PreToolUse" in notes and "pre-bash" in notes and "--tool codex" in notes


def test_critere_1_hooks_json_de_l_usine_deja_pose_reste_identique(home: Path, repo: Path) -> None:
    (home / ".codex").mkdir(parents=True)
    install(home, repo=repo, now=NOW)
    first = (home / ".codex" / "hooks.json").read_text()
    install(home, repo=repo, now=NOW)
    assert (home / ".codex" / "hooks.json").read_text() == first


def test_critere_1_dry_run_ne_cree_pas_hooks_json_codex(home: Path, repo: Path) -> None:
    (home / ".codex").mkdir(parents=True)
    install(home, repo=repo, dry_run=True, now=NOW)
    assert not (home / ".codex" / "hooks.json").exists()


def test_critere_1_l_adaptateur_codex_ne_passe_pas_le_profil_factory() -> None:
    for resume_id in (None, "01a252d8-8d9f-7260-9ac3-7339fe26334c"):
        argv = tools.ADAPTERS["codex"].invocation(spec("codex", resume_id=resume_id)).argv
        assert "-p" not in argv and "--profile" not in argv
        assert not any(a.startswith("--profile=") for a in argv)


def test_critere_1_le_hook_codex_exige_factory_delegate() -> None:
    assert tools.ADAPTERS["codex"].requires_delegate_env is True


def test_critere_1_hors_de_l_usine_le_hook_codex_ne_gene_pas_la_session() -> None:
    payload = json.loads(FIXTURE.read_text())
    payload["tool_input"]["command"] = f"cat {GIT_DIR}/config"
    assert hook("--tool", "codex", payload=payload, delegate=False).returncode == 0
    assert hook("--tool", "codex", payload=payload, delegate=True).returncode == 2


# --- critère 2 : la fixture enregistrée est rejouée ------------------------------------------


def test_critere_2_la_fixture_est_l_entree_reelle_de_codex() -> None:
    data = json.loads(FIXTURE.read_text())
    assert data["hook_event_name"] == "PreToolUse"
    assert data["tool_name"] == "Bash"
    assert data["tool_input"]["command"] == "echo bonjour"
    assert {"session_id", "turn_id", "transcript_path", "cwd", "tool_use_id"} <= set(data)


def test_critere_2_le_hook_codex_laisse_passer_la_commande_de_la_fixture() -> None:
    result = hook("--tool", "codex", payload=FIXTURE.read_text(), delegate=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("command", ["git commit -m x", "git push", f"cat {GIT_DIR}/config"])
def test_critere_2_le_hook_codex_refuse_par_le_code_2_sur_la_fixture_modifiee(
    command: str,
) -> None:
    payload = json.loads(FIXTURE.read_text())
    payload["tool_input"]["command"] = command
    result = hook("--tool", "codex", payload=payload, delegate=True)
    assert result.returncode == 2
    assert result.stderr.strip() and result.stdout == ""


def test_critere_2_un_outil_qui_n_est_pas_le_shell_passe_sur_la_fixture() -> None:
    payload = json.loads(FIXTURE.read_text())
    payload["tool_name"] = "apply_patch"
    payload["tool_input"] = {}
    assert hook("--tool", "codex", payload=payload, delegate=True).returncode == 0


def test_critere_2_la_marche_d_approbation_dit_de_lancer_codex_et_d_accepter(
    home: Path, repo: Path
) -> None:
    (home / ".codex").mkdir(parents=True)
    report = install(home, repo=repo, now=NOW)
    [note] = approval(report.notes)
    assert "codex" in note.lower()
    assert "-p factory" not in note and "--dangerously-bypass-hook-trust" not in note
    assert "redemand" in note.lower()  # toute modification de l'entrée redemande l'approbation


def test_critere_2_la_marche_d_approbation_ne_s_affiche_qu_a_la_creation_du_fichier(
    home: Path, repo: Path
) -> None:
    (home / ".codex").mkdir(parents=True)
    assert approval(install(home, repo=repo, now=NOW).notes)  # création
    assert not approval(install(home, repo=repo, now=NOW).notes)  # fichier déjà posé, identique
    (home / ".codex" / "hooks.json").write_text('{"hooks": {}}\n')
    assert not approval(install(home, repo=repo, now=NOW).notes)  # fichier différent


def test_critere_2_la_marche_d_approbation_s_affiche_aussi_en_ligne_de_commande(
    home: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (home / ".codex").mkdir(parents=True)
    capsys.readouterr()
    assert main(["install", "--home", str(home)]) == 0
    out = capsys.readouterr()
    assert "approuv" in (out.out + out.err).lower()


# --- critère 3 : les hooks de l'utilisateur entrent dans l'instantané ------------------------

USER_HOOKS = [".gemini/config/hooks.json", ".codex/hooks.json"]


@pytest.fixture
def user_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    fake = tmp_path / "perso"
    fake.mkdir()
    monkeypatch.setenv("HOME", str(fake))
    return fake


@pytest.mark.parametrize("rel", USER_HOOKS)
def test_critere_3_hook_utilisateur_cree_entre_next_et_advance_refuse_le_passage(
    world: Env, capsys: pytest.CaptureFixture[str], user_home: Path, rel: str
) -> None:
    passage(world, capsys)
    implement(world)
    path = user_home / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"hooks": {}}\n')
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert rel in out, out
    assert_attempt_only(world)


@pytest.mark.parametrize("rel", USER_HOOKS)
def test_critere_3_hook_utilisateur_modifie_entre_next_et_advance_refuse_le_passage(
    world: Env, capsys: pytest.CaptureFixture[str], user_home: Path, rel: str
) -> None:
    path = user_home / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"hooks": {}}\n')
    passage(world, capsys)
    implement(world)
    path.write_text('{"hooks": {"PreToolUse": []}}\n')
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert rel in out, out
    assert_attempt_only(world)


@pytest.mark.parametrize("rel", USER_HOOKS)
def test_critere_3_hook_utilisateur_supprime_entre_next_et_advance_refuse_le_passage(
    world: Env, capsys: pytest.CaptureFixture[str], user_home: Path, rel: str
) -> None:
    path = user_home / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"hooks": {}}\n')
    passage(world, capsys)
    implement(world)
    path.unlink()
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert rel in out, out
    assert_attempt_only(world)


def test_critere_3_hooks_utilisateur_inchanges_le_passage_est_accepte(
    world: Env, capsys: pytest.CaptureFixture[str], user_home: Path
) -> None:
    for rel in USER_HOOKS:
        (user_home / rel).parent.mkdir(parents=True, exist_ok=True)
        (user_home / rel).write_text('{"hooks": {}}\n')
    passage(world, capsys)
    implement(world)
    code, out = advance_cli(world, capsys)
    assert code == 0, out


# --- critère 4 : install ignore l'outil dont les dossiers sortent de son dossier (C19) -------


def agents_dir(home: Path) -> Path:
    (home / ".agents" / "skills" / "partage").mkdir(parents=True)
    (home / ".agents" / "skills" / "partage" / "SKILL.md").write_text("partagé\n")
    (home / ".agents" / ".skill-lock.json").write_text("{}\n")
    return home / ".agents"


@pytest.mark.parametrize("tool_dir", [".codex", ".gemini"])
def test_critere_4_dossier_d_outil_qui_se_resout_sous_agents_fait_sauter_l_outil(
    home: Path, repo: Path, tool_dir: str
) -> None:
    agents = agents_dir(home)
    (agents / "outil").mkdir()
    (home / tool_dir).symlink_to(agents / "outil")
    before = tree(agents)
    report = install(home, repo=repo, now=NOW)
    assert tree(agents) == before
    assert any(tool_dir in n and "ignor" in n for n in report.notes), report.notes


def test_critere_4_dossier_d_outil_egal_a_agents_fait_sauter_l_outil(
    home: Path, repo: Path
) -> None:
    agents = agents_dir(home)
    (home / ".codex").symlink_to(agents)
    before = tree(agents)
    report = install(home, repo=repo, now=NOW)
    assert tree(agents) == before
    assert any(".codex" in n and "ignor" in n for n in report.notes), report.notes


def test_critere_4_dossier_d_outil_sous_agents_par_lien_relatif_fait_sauter_l_outil(
    home: Path, repo: Path
) -> None:
    agents = agents_dir(home)
    (home / ".gemini").symlink_to(Path(".agents"))  # lien relatif
    before = tree(agents)
    report = install(home, repo=repo, now=NOW)
    assert tree(agents) == before
    assert any(".gemini" in n and "ignor" in n for n in report.notes), report.notes


@pytest.mark.parametrize("skills", [".codex/skills", ".gemini/config/skills"])
def test_critere_4_dossier_de_skills_fichier_ordinaire_fait_sauter_l_outil(
    home: Path, repo: Path, skills: str
) -> None:
    (home / skills).parent.mkdir(parents=True)
    (home / skills).write_text("pas un dossier\n")
    tool_dir = skills.split("/")[0]
    report = install(home, repo=repo, now=NOW)  # ni exception ni écriture dans le fichier
    assert (home / skills).read_text() == "pas un dossier\n"
    assert any(tool_dir in n and "ignor" in n for n in report.notes), report.notes
    assert not (home / tool_dir / "hooks.json").exists()
    assert not (home / tool_dir / "config" / "hooks.json").exists()


@pytest.mark.parametrize("link_rel", [".codex/skills", ".gemini/config/skills", ".gemini/config"])
def test_critere_4_la_note_de_saut_dit_que_l_outil_est_ignore(
    home: Path, repo: Path, link_rel: str
) -> None:
    """Note 11-2 : le texte de la note, pas une sortie non vide."""
    agents = agents_dir(home)
    (home / ".codex").mkdir()
    (home / ".gemini" / "config").mkdir(parents=True)
    link = home / link_rel
    if link.is_dir():
        link.rmdir()
    link.symlink_to(agents if link_rel.endswith("config") else agents / "skills")
    report = install(home, repo=repo, now=NOW)
    tool_dir = link_rel.split("/")[0]
    assert any(tool_dir in n and "ignor" in n for n in report.notes), report.notes


def test_critere_4_l_autre_outil_reste_installe_quand_un_seul_est_ignore(
    home: Path, repo: Path
) -> None:
    agents = agents_dir(home)
    (home / ".codex").symlink_to(agents)
    (home / ".gemini").mkdir()
    install(home, repo=repo, now=NOW)
    assert (home / ".gemini" / "config" / "skills" / "tdd").is_symlink()


# --- critère 5 : $CODEX_HOME -----------------------------------------------------------------


def test_critere_5_install_ecrit_dans_codex_home_quand_la_variable_est_posee(
    home: Path, repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    alt = home / "codex-ailleurs"  # sous --home : seul cas où CODEX_HOME sert (revue 18-security-1)
    alt.mkdir(parents=True)
    monkeypatch.setenv("CODEX_HOME", str(alt))
    install(home, repo=repo, now=NOW)
    assert (alt / "skills" / "tdd").is_symlink()
    assert "--tool codex" in (alt / "hooks.json").read_text()
    assert not (home / ".codex").exists()


def test_critere_5_avec_codex_home_le_dossier_par_defaut_n_est_pas_touche(
    home: Path, repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (home / ".codex").mkdir(parents=True)
    (home / ".codex" / "config.toml").write_text('model = "x"\n')
    alt = tmp_path / "codex-ailleurs"
    alt.mkdir()
    monkeypatch.setenv("CODEX_HOME", str(alt))
    before = tree(home / ".codex")
    install(home, repo=repo, now=NOW)
    assert tree(home / ".codex") == before


def test_critere_5_sans_codex_home_le_dossier_par_defaut_sert(home: Path, repo: Path) -> None:
    (home / ".codex").mkdir(parents=True)
    install(home, repo=repo, now=NOW)
    assert (home / ".codex" / "hooks.json").is_file()


# --- critère 6 : roles set et reset écrivent par descripteur (C13) ---------------------------


@pytest.fixture
def site(tmp_path: Path) -> Path:
    project = tmp_path / "atelier"
    project.mkdir()
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    return project


def refused(capsys: pytest.CaptureFixture[str], argv: list[str]) -> str:
    capsys.readouterr()
    assert run(argv) == 1
    err = capsys.readouterr().err
    assert "Refusé : " in err and "Traceback" not in err
    return err


@pytest.mark.parametrize("command", [["set", "developer", "codex"], ["reset", "developer"]])
def test_critere_6_dossier_factory_remplace_par_un_lien_apres_le_controle_laisse_la_cible_intacte(
    site: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    command: list[str],
) -> None:
    (site / ".factory").mkdir()
    (site / ".factory" / "config.toml").write_text(
        '[roles.developer]\ntool = "agy"\ntimeout_minutes = 30\n'
    )
    victime = tmp_path / "victime"
    victime.mkdir()
    (victime / "config.toml").write_text("VICTIME\n")
    planted: list[int] = []
    real_loads = tomllib.loads

    def plant(text: str, *args: object, **kwargs: object) -> dict[str, object]:
        result: dict[str, object] = real_loads(text, *args, **kwargs)  # type: ignore[arg-type]
        if not planted:  # contrôle du lien déjà passé, écriture pas encore faite
            planted.append(1)
            (site / ".factory").rename(site / ".factory-ancien")
            (site / ".factory").symlink_to(victime)
        return result

    monkeypatch.setattr(tomllib, "loads", plant)
    capsys.readouterr()
    code = run(["roles", *command, "--project", str(site)])
    err = capsys.readouterr().err
    assert planted, "le test n'a pas posé le lien"
    assert {p.name: p.read_text() for p in victime.iterdir()} == {"config.toml": "VICTIME\n"}
    assert code in (0, 1) and "Traceback" not in err


def test_critere_6_set_ouvre_le_dossier_par_descripteur_sans_suivre_de_lien(
    site: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    opened: list[tuple[int, int | None]] = []
    real_open = os.open

    def spy(path: object, flags: int, *args: object, **kwargs: object) -> int:
        if str(path).endswith(".factory"):
            opened.append((flags, kwargs.get("dir_fd")))  # type: ignore[arg-type]
        return real_open(path, flags, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(os, "open", spy)
    assert run(["roles", "set", "developer", "codex", "--project", str(site)]) == 0
    capsys.readouterr()
    assert any(f & os.O_NOFOLLOW and f & os.O_DIRECTORY for f, _ in opened), opened
    assert (site / ".factory" / "config.toml").is_file()


@pytest.mark.parametrize("command", [["set", "developer", "codex"], ["reset", "developer"]])
def test_critere_6_un_verrou_de_delegation_tenu_fait_refuser_l_ecriture(
    site: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    (site / ".factory").mkdir()
    table = site / ".factory" / "config.toml"
    table.write_text('[roles.developer]\ntool = "agy"\ntimeout_minutes = 30\n')
    lock.claim(site, "codex", "gpt-6")
    lock.set_delegation(site, "developer", "codex", "gpt-6", datetime.now() + timedelta(hours=1))
    before = table.read_text()
    err = refused(capsys, ["roles", *command, "--project", str(site)])
    assert "délégation" in err or "verrou" in err
    assert table.read_text() == before


def test_critere_6_sans_verrou_de_delegation_l_ecriture_passe(
    site: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lock.claim(site, "codex", "gpt-6")  # verrou pris, aucune délégation en cours
    assert run(["roles", "set", "developer", "codex", "--project", str(site)]) == 0
    capsys.readouterr()
    assert "codex" in (site / ".factory" / "config.toml").read_text()


def test_critere_6_la_regle_de_c13_decrit_le_descripteur_et_le_verrou() -> None:
    [ligne] = [x for x in ARCHITECTURE.read_text().splitlines() if x.startswith("| C13 |")]
    assert "O_NOFOLLOW" in ligne and "dir_fd" in ligne
    assert "verrou de délégation" in ligne
    assert "lien symbolique" in ligne and ".factory" in ligne
    # l'ancienne phrase promettait l'écriture sûre par le seul `os.replace` d'un temporaire
    assert "le contrôle et l'écriture (`os.replace` d'un temporaire)" not in ligne


# --- notes du ticket -------------------------------------------------------------------------


@pytest.mark.parametrize("name", list(tools.ADAPTERS))
def test_note_chaque_adaptateur_declare_s_il_lit_l_appel_d_outil_du_hook(name: str) -> None:
    assert isinstance(tools.ADAPTERS[name].hook_reads_tool_call, bool)


def test_note_seul_agy_lit_l_appel_d_outil_du_hook() -> None:
    declared = {n: a.hook_reads_tool_call for n, a in tools.ADAPTERS.items()}
    assert declared == {"agy": True, "codex": False, "claude-code": False}


def test_note_le_hook_n_a_plus_de_test_sur_le_nom_agy() -> None:
    source = (Path(__file__).parent.parent / "factory" / "hook.py").read_text()
    assert 'tool == "agy"' not in source and "tool == 'agy'" not in source


@pytest.fixture
def cli_project(tmp_path: Path) -> Iterator[Path]:
    project = tmp_path / "p"
    (project / ".codex").mkdir(parents=True)
    yield project


def test_note_empreinte_le_bit_executable_compte(cli_project: Path) -> None:
    script = cli_project / ".codex" / "hook.sh"
    script.write_text("#!/bin/sh\n")
    script.chmod(0o644)
    before = gitops.cli_config_fingerprint(cli_project)
    script.chmod(0o755)
    assert gitops.cli_config_fingerprint(cli_project) != before
    script.chmod(0o644)
    assert gitops.cli_config_fingerprint(cli_project) == before


def test_note_empreinte_les_dossiers_ordinaires_comptent_dans_le_plafond(
    cli_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gitops, "CLI_MAX_FILES", 5)
    for i in range(10):
        (cli_project / ".codex" / f"d{i}").mkdir()  # dossiers vides, aucun fichier
    with pytest.raises(gitops.ConfigTooBig):
        gitops.cli_config_fingerprint(cli_project)


def test_note_empreinte_un_petit_nombre_de_dossiers_passe(
    cli_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gitops, "CLI_MAX_FILES", 5)
    for i in range(3):
        (cli_project / ".codex" / f"d{i}").mkdir()
    gitops.cli_config_fingerprint(cli_project)


def _vanishing_walk(monkeypatch: pytest.MonkeyPatch) -> None:
    """Un fichier listé par le parcours de `.codex` n'existe plus quand l'empreinte le lit."""
    real_walk = os.walk

    def walk(top: Any, *args: Any, **kwargs: Any) -> Iterator[tuple[str, list[str], list[str]]]:
        if str(top).endswith(".codex"):
            yield (str(top), [], ["fantome.md"])
        else:
            yield from real_walk(top, *args, **kwargs)

    monkeypatch.setattr(os, "walk", walk)


def test_note_empreinte_fichier_retire_pendant_le_parcours_donne_un_refus_nomme(
    cli_project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _vanishing_walk(monkeypatch)
    with pytest.raises(gitops.GitError) as raised:
        gitops.cli_config_fingerprint(cli_project)
    assert "fantome.md" in str(raised.value)


def test_note_empreinte_fichier_retire_pendant_le_parcours_next_refuse_sans_trace(
    world: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    (world.project / ".codex").mkdir()
    _vanishing_walk(monkeypatch)
    capsys.readouterr()
    assert run(["next", "demo", "--project", str(world.project)]) == 1
    err = capsys.readouterr().err
    assert "Refusé : " in err and "fantome.md" in err and "Traceback" not in err
