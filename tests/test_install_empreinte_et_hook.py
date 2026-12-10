"""Ticket 11, notes de revue 09-1 et 09-security-1 (contrat du ticket).

Règles fixées ici :
- `gitops.cli_config_fingerprint` couvre tout fichier régulier sous `.codex/` et `.agents/`
  (skills, règles, workflows, hooks), en plus de `.codex/config.toml`.
- Un lien symbolique n'est jamais suivi : l'empreinte contient le texte du lien, pas sa cible.
  Changer la cible du lien change l'empreinte ; changer le contenu visé ne la change pas.
- Un fichier est lu en entier, par blocs (64 Kio) dans `hashlib` : la mémoire reste bornée et
  tout changement est vu, même de même taille et au milieu d'un gros fichier.
- Chaque adaptateur déclare `shell_tool_name` (nom de son outil shell) et
  `requires_delegate_env` (le hook ne s'applique que sous `FACTORY_DELEGATE`) ; `hook` les lit.
"""

from __future__ import annotations

import json
import tracemalloc
from pathlib import Path

import pytest

# `world` est la fixture du ticket 08 (ticket 01 en phase `code`, faux PATH)
from test_advance_passage_delegue import (  # noqa: F401
    advance_cli,
    implement,
    usine,
)
from test_advance_passage_delegue import world as t08_world  # noqa: F401
from test_delegate import Env
from test_lecture_seule_et_hooks import (
    assert_attempt_only,
    passage,
    refused_for_cli_config,
)

from factory import gitops, hook, tools

AGENT = "factory-developer"
GIT_DIR = ".g" + "it"


@pytest.fixture
def world(request: pytest.FixtureRequest) -> Env:
    env: Env = request.getfixturevalue("t08_world")
    return env


WATCHED = [
    ".agents/skills/mon-skill/SKILL.md",
    ".agents/rules/regle.md",
    ".agents/workflows/flux.md",
    ".codex/skills/mon-skill/SKILL.md",
    ".codex/hooks.json",
    ".codex/prompts/p.md",
]


@pytest.mark.parametrize("rel", WATCHED)
def test_note_empreinte_fichier_cree_pendant_le_passage_refuse_le_passage(
    world: Env, capsys: pytest.CaptureFixture[str], rel: str
) -> None:
    passage(world, capsys)
    implement(world)
    path = world.project / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# préparé par l'agent\n")
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert refused_for_cli_config(out, rel), out
    assert_attempt_only(world)


@pytest.mark.parametrize("rel", WATCHED)
def test_note_empreinte_fichier_modifie_pendant_le_passage_refuse_le_passage(
    world: Env, capsys: pytest.CaptureFixture[str], rel: str
) -> None:
    path = world.project / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# avant\n")
    passage(world, capsys)
    implement(world)
    path.write_text("# après\n")
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert refused_for_cli_config(out, rel), out
    assert_attempt_only(world)


def test_note_empreinte_sans_changement_le_passage_est_accepte(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    for rel in WATCHED:
        path = world.project / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# stable\n")
    passage(world, capsys)
    implement(world)
    code, out = advance_cli(world, capsys)
    assert code == 0, out


def test_note_empreinte_cible_d_un_lien_modifiee_n_est_pas_suivie(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    outside = tmp_path / "ailleurs"
    outside.mkdir()
    (outside / "SKILL.md").write_text("avant\n")
    link = world.project / ".agents" / "skills" / "lie"
    link.parent.mkdir(parents=True)
    link.symlink_to(outside)
    passage(world, capsys)
    implement(world)
    (outside / "SKILL.md").write_text("après\n")
    code, out = advance_cli(world, capsys)
    assert code == 0, out


def test_note_empreinte_lien_repointe_pendant_le_passage_refuse_le_passage(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    link = world.project / ".codex" / "skills" / "lie"
    link.parent.mkdir(parents=True)
    link.symlink_to(tmp_path / "a")
    passage(world, capsys)
    implement(world)
    link.unlink()
    link.symlink_to(tmp_path / "b")
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert_attempt_only(world)


def test_note_empreinte_gros_fichier_croissance_vue_et_memoire_bornee(tmp_path: Path) -> None:
    project = tmp_path / "p"
    big = project / ".codex" / "skills" / "gros.bin"
    big.parent.mkdir(parents=True)
    with big.open("wb") as handle:
        handle.truncate(64 * 1024 * 1024)  # fichier creux : 64 Mio
    tracemalloc.start()
    try:
        before = gitops.cli_config_fingerprint(project)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 16 * 1024 * 1024, f"empreinte non bornée : {peak} octets"
    with big.open("ab") as handle:
        handle.write(b"x")
    assert gitops.cli_config_fingerprint(project) != before


def test_note_empreinte_gros_fichier_changement_de_meme_taille_au_milieu_est_vu(
    tmp_path: Path,
) -> None:
    project = tmp_path / "p"
    big = project / ".codex" / "skills" / "gros.bin"
    big.parent.mkdir(parents=True)
    with big.open("wb") as handle:
        handle.truncate(64 * 1024 * 1024)
    before = gitops.cli_config_fingerprint(project)
    with big.open("r+b") as handle:
        handle.seek(32 * 1024 * 1024)
        handle.write(b"x")
    assert big.stat().st_size == 64 * 1024 * 1024
    assert gitops.cli_config_fingerprint(project) != before


# --- Hook derrière ToolAdapter ------------------------------------------------------------


@pytest.mark.parametrize("name", list(tools.ADAPTERS))
def test_note_hook_chaque_adaptateur_declare_son_outil_shell_et_le_besoin_de_delegation(
    name: str,
) -> None:
    adapter = tools.ADAPTERS[name]
    assert isinstance(adapter.shell_tool_name, str) and adapter.shell_tool_name
    assert isinstance(adapter.requires_delegate_env, bool)


def test_note_hook_valeurs_declarees_par_outil() -> None:
    declared = {n: (a.shell_tool_name, a.requires_delegate_env) for n, a in tools.ADAPTERS.items()}
    assert declared["codex"] == ("Bash", True)
    assert declared["agy"] == ("run_command", True)
    assert declared["claude-code"] == ("Bash", False)


def run_hook(tool: str, payload: dict[str, object]) -> int:
    return hook.main(["pre-bash", AGENT, "--tool", tool], stdin=json.dumps(payload))


def test_note_hook_le_nom_de_l_outil_shell_vient_de_l_adaptateur(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FACTORY_DELEGATE", "1")
    monkeypatch.setattr(tools.ADAPTERS["codex"], "shell_tool_name", "Shell")
    # Entrée sans commande : refusée si c'est l'outil shell déclaré, ignorée sinon.
    assert run_hook("codex", {"tool_name": "Shell", "tool_input": {}}) != 0
    assert run_hook("codex", {"tool_name": "Bash", "tool_input": {}}) == 0


def test_note_hook_l_exigence_de_delegation_vient_de_l_adaptateur(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("FACTORY_DELEGATE", raising=False)
    bad: dict[str, object] = {
        "tool_name": "Bash",
        "tool_input": {"command": f"cat {GIT_DIR}/config"},
    }
    assert (
        run_hook("codex", bad) == 0
    )  # codex exige FACTORY_DELEGATE : hors de l'usine, ne gêne pas
    monkeypatch.setattr(tools.ADAPTERS["codex"], "requires_delegate_env", False)
    assert run_hook("codex", bad) != 0  # déclaré sans exigence : le filtre agit partout
    monkeypatch.setattr(tools.ADAPTERS["codex"], "requires_delegate_env", True)
    monkeypatch.setenv("FACTORY_DELEGATE", "1")
    assert run_hook("codex", bad) != 0
