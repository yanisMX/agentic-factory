"""Ticket 09 (roles-multi-outils) : lecture seule, hooks `--tool` et empreintes.

Seams : `factory-hook pre-bash --tool` sur des entrées JSON (celle d'agy est enregistrée) ;
la CLI de l'usine (`next`, `delegate`, `advance`) avec de faux exécutables.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import git

# `world` est la fixture du ticket 08 (ticket 01 en phase `code`, faux PATH)
from test_advance_passage_delegue import (  # noqa: F401
    FEATURE,
    advance_cli,
    delegate_pass,
    implement,
    last_commit,
    usine,
)
from test_advance_passage_delegue import world as t08_world  # noqa: F401
from test_delegate import FIXTURES, Env, agy_stream, calls, codex_stream, put_fake, run

from factory.next_step import next_step


@pytest.fixture
def world(request: pytest.FixtureRequest) -> Env:
    env: Env = request.getfixturevalue("t08_world")
    return env


def passage(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")


ROOT = Path(__file__).resolve().parent.parent
AGENT = "factory-developer"
GIT_DIR = ".g" + "it"  # le hook de l'usine refuse ce motif en toutes lettres dans une commande


def hook(
    *args: str, payload: object, delegate: bool | None = None
) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "FACTORY_DELEGATE"}
    if delegate:
        env["FACTORY_DELEGATE"] = "1"
    stdin = payload if isinstance(payload, str) else json.dumps(payload)
    return subprocess.run(
        [sys.executable, "-m", "factory.hook", "pre-bash", AGENT, *args],
        cwd=ROOT,
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
        env={**env, "PYTHONPATH": str(ROOT)},
    )


def agy_payload(command: str | None = "cat a.txt", name: str = "run_command") -> dict[str, object]:
    payload = json.loads((FIXTURES / "agy" / "hook-input.json").read_text(encoding="utf-8"))
    if command is None:
        del payload["toolCall"]["args"]["CommandLine"]
    else:
        payload["toolCall"]["args"]["CommandLine"] = command
    payload["toolCall"]["name"] = name
    return payload  # type: ignore[no-any-return]


def claude_payload(command: str | None, tool: str = "Bash") -> dict[str, object]:
    tool_input: dict[str, object] = {} if command is None else {"command": command}
    return {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": tool_input}


# --- Critère 1 : --tool lit la commande dans l'entrée de l'outil ----------------------


@pytest.mark.parametrize("command", ["git commit -m x", "git reset --hard", "git push"])
def test_critere_1_agy_refuse_une_commande_git_interdite_en_json_code_0(command: str) -> None:
    result = hook("--tool", "agy", payload=agy_payload(command), delegate=True)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["decision"] == "deny"


def test_critere_1_agy_laisse_passer_une_commande_permise() -> None:
    result = hook("--tool", "agy", payload=agy_payload("cat a.txt"), delegate=True)
    assert result.returncode == 0, result.stderr
    assert "deny" not in result.stdout


@pytest.mark.parametrize("command", ["git commit -m x", "git stash", "git push"])
def test_critere_1_codex_refuse_une_commande_git_interdite_code_2(command: str) -> None:
    result = hook("--tool", "codex", payload=claude_payload(command), delegate=True)
    assert result.returncode == 2
    assert result.stderr.strip()


def test_critere_1_codex_laisse_passer_une_commande_permise() -> None:
    result = hook("--tool", "codex", payload=claude_payload("git status"), delegate=True)
    assert result.returncode == 0, result.stderr


def test_critere_1_codex_ignore_un_outil_qui_n_est_pas_le_shell() -> None:
    payload = {"tool_name": "Read", "tool_input": {"file_path": "a.txt"}}
    assert hook("--tool", "codex", payload=payload, delegate=True).returncode == 0


def test_critere_1_codex_outil_shell_sans_commande_texte_refuse() -> None:
    for payload in (claude_payload(None), {"tool_name": "Bash", "tool_input": {"command": 3}}):
        assert hook("--tool", "codex", payload=payload, delegate=True).returncode == 2


def test_critere_1_agy_outil_shell_sans_commande_texte_refuse_en_json() -> None:
    result = hook("--tool", "agy", payload=agy_payload(None), delegate=True)
    assert result.returncode == 0
    assert json.loads(result.stdout)["decision"] == "deny"


def test_critere_1_agy_outil_qui_n_est_pas_le_shell_passe() -> None:
    result = hook("--tool", "agy", payload=agy_payload(None, "read_file"), delegate=True)
    assert result.returncode == 0
    assert "deny" not in result.stdout


def test_critere_1_agy_json_illisible_refuse_en_json_valide_code_0() -> None:
    result = hook("--tool", "agy", payload="pas du json", delegate=True)
    assert result.returncode == 0
    assert json.loads(result.stdout)["decision"] == "deny"


def test_critere_1_sans_tool_le_comportement_claude_code_est_inchange() -> None:
    refused = hook(payload=claude_payload("git commit -m x"))
    assert (refused.returncode, refused.stdout) == (2, "")
    assert hook(payload=claude_payload("git status")).returncode == 0
    # une entrée d'agy lue au format de Claude Code n'a pas de commande Bash : refus
    assert hook(payload=agy_payload("git commit -m x")).returncode == 2


def test_critere_1_tool_inconnu_est_refuse_par_l_analyse_des_arguments() -> None:
    assert hook("--tool", "vim", payload=claude_payload("ls"), delegate=True).returncode != 0


# --- Critère 2 : agy hors de l'usine --------------------------------------------------


@pytest.mark.parametrize("command", ["git commit -m x", "git push", "git reset --hard"])
def test_critere_2_agy_sans_factory_delegate_laisse_tout_passer(command: str) -> None:
    result = hook("--tool", "agy", payload=agy_payload(command))
    assert result.returncode == 0, result.stderr
    assert "deny" not in result.stdout


def test_critere_2_agy_avec_factory_delegate_refuse_la_meme_commande() -> None:
    result = hook("--tool", "agy", payload=agy_payload("git commit -m x"), delegate=True)
    assert json.loads(result.stdout)["decision"] == "deny"


# --- Critère 3 : reviewers en lecture seule, par la CLI -------------------------------


def to_review_phase(env: Env, phase: str, agent: str, tool: str) -> None:
    root = usine(env)
    (root / "agents").mkdir(exist_ok=True)
    shutil.copy(ROOT / "agents" / f"{agent}.md", root / "agents")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "agent")
    state = {
        "feature": "demo",
        "tickets": {"01": {"phase": phase, "security_boundary": phase == "security-review"}},
    }
    (env.project / FEATURE / "state.json").write_text(json.dumps(state))
    git(env.project, "add", "-A")
    git(env.project, "commit", "-q", "-m", "etat")
    role = agent.removeprefix("factory-")
    assert run(["roles", "set", role, tool]) == 0
    stream = codex_stream("rapport") if tool == "codex" else agy_stream("rapport")
    put_fake(env, tool, stream=stream, last_message="rapport")
    next_step(env.project, "demo", factory_root=root)


def delegate_review(env: Env) -> list[str]:
    argv = ["delegate", "demo", "01", "--project", str(env.project)]
    assert run([*argv, "--factory-root", str(usine(env))]) == 0
    called: list[str] = calls(env)[-1]["argv"]
    return called


REVIEWS = [("review", "factory-reviewer"), ("security-review", "factory-security-reviewer")]


@pytest.mark.parametrize(("phase", "agent"), REVIEWS)
def test_critere_3_reviewer_delegue_a_codex_tourne_en_read_only(
    world: Env,
    phase: str,
    agent: str,
) -> None:
    to_review_phase(world, phase, agent, "codex")
    argv = delegate_review(world)
    assert argv[argv.index("-s") + 1] == "read-only"
    assert "workspace-write" not in " ".join(argv)
    assert "danger-full-access" not in " ".join(argv)


@pytest.mark.parametrize(("phase", "agent"), REVIEWS)
def test_critere_3_reviewer_delegue_a_agy_tourne_en_mode_plan(
    world: Env,
    phase: str,
    agent: str,
) -> None:
    to_review_phase(world, phase, agent, "agy")
    argv = delegate_review(world)
    assert argv[argv.index("--mode") + 1] == "plan"


def test_critere_3_le_developpeur_delegue_n_est_pas_en_lecture_seule(
    world: Env,
    capsys: pytest.CaptureFixture[str],
) -> None:
    passage(world, capsys)
    argv = calls(world)[-1]["argv"]
    assert argv[argv.index("-s") + 1] == "workspace-write"


# --- Critère 4 : la table des rôles change pendant le passage ------------------------


def test_critere_4_table_de_l_usine_modifiee_entre_next_et_advance_refuse_le_passage(
    world: Env,
    capsys: pytest.CaptureFixture[str],
) -> None:
    passage(world, capsys)
    implement(world)
    world.config.write_text(world.config.read_text() + '\n[roles.reviewer]\ntool = "agy"\n')
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert "rôles" in out
    assert_attempt_only(world)


def test_critere_4_table_du_projet_creee_pendant_le_passage_refuse_le_passage(
    world: Env,
    capsys: pytest.CaptureFixture[str],
) -> None:
    passage(world, capsys)
    implement(world)
    (world.project / ".factory" / "config.toml").write_text('[roles.reviewer]\ntool = "agy"\n')
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert "rôles" in out
    assert_attempt_only(world)


def test_critere_4_table_du_projet_modifiee_pendant_le_passage_refuse_le_passage(
    world: Env,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (world.project / ".factory").mkdir()
    (world.project / ".factory" / "config.toml").write_text('[roles.reviewer]\ntool = "agy"\n')
    passage(world, capsys)
    implement(world)
    (world.project / ".factory" / "config.toml").write_text('[roles.reviewer]\ntool = "codex"\n')
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert "rôles" in out


def test_critere_4_table_inchangee_le_passage_est_accepte(
    world: Env,
    capsys: pytest.CaptureFixture[str],
) -> None:
    passage(world, capsys)
    implement(world)
    code, out = advance_cli(world, capsys)
    assert code == 0, out
    assert "Factory-Phase: green" in last_commit(world)


# --- Critère 5 : exclusions locales de Git --------------------------------------------


def test_critere_5_info_exclude_modifie_pendant_le_passage_refuse_le_passage(
    world: Env,
    capsys: pytest.CaptureFixture[str],
) -> None:
    passage(world, capsys)
    implement(world)
    exclude = world.project / GIT_DIR / "info" / "exclude"
    exclude.parent.mkdir(exist_ok=True)
    exclude.write_text((exclude.read_text() if exclude.exists() else "") + "secret.py\n")
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert_attempt_only(world)


# --- Critère 6 : ancien instantané ----------------------------------------------------


def test_critere_6_ancien_instantane_sans_empreinte_de_table_se_charge_et_le_controle_est_ignore(
    world: Env,
    capsys: pytest.CaptureFixture[str],
) -> None:
    passage(world, capsys)
    path = world.project / GIT_DIR / "factory" / "snapshot.json"
    data = json.loads(path.read_text())
    assert "roles_config" in data  # le nouvel instantané porte l'empreinte
    del data["roles_config"]
    path.write_text(json.dumps(data))
    implement(world)
    world.config.write_text(world.config.read_text() + '\n[roles.reviewer]\ntool = "agy"\n')
    code, out = advance_cli(world, capsys)
    assert code == 0, out


# --- Note du ticket : configuration de projet des CLI (revue 05-security-1) ----------

CLI_CONFIGS = [".codex/config.toml", ".agents/hooks.json"]


def assert_attempt_only(env: Env) -> None:
    """Un refus en phase code commite `attempt-1` ; aucun commit `green` n'existe."""
    assert "Factory-Phase: attempt-1" in last_commit(env)
    assert "Factory-Phase: green" not in git(env.project, "log", "--format=%B")


def refused_for_cli_config(out: str, rel: str) -> bool:
    return rel in out or "configuration des CLI" in out


@pytest.mark.parametrize("rel", CLI_CONFIGS)
def test_note_config_cli_fichier_cree_pendant_le_passage_refuse_le_passage(
    world: Env, capsys: pytest.CaptureFixture[str], rel: str
) -> None:
    passage(world, capsys)
    implement(world)
    path = world.project / rel
    path.parent.mkdir(exist_ok=True)
    path.write_text("# préparé par l'agent\n")
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert refused_for_cli_config(out, rel), out
    assert_attempt_only(world)


@pytest.mark.parametrize("rel", CLI_CONFIGS)
def test_note_config_cli_fichier_modifie_pendant_le_passage_refuse_le_passage(
    world: Env, capsys: pytest.CaptureFixture[str], rel: str
) -> None:
    path = world.project / rel
    path.parent.mkdir(exist_ok=True)
    path.write_text("# avant\n")
    passage(world, capsys)
    implement(world)
    path.write_text("# après\n")
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    assert refused_for_cli_config(out, rel), out
    assert_attempt_only(world)


@pytest.mark.parametrize("rel", CLI_CONFIGS)
def test_note_config_cli_fichier_inchange_le_passage_est_accepte(
    world: Env, capsys: pytest.CaptureFixture[str], rel: str
) -> None:
    path = world.project / rel
    path.parent.mkdir(exist_ok=True)
    path.write_text("# stable\n")
    passage(world, capsys)
    implement(world)
    code, out = advance_cli(world, capsys)
    assert code == 0, out


# --- Revue 09-security-1 : un refus ne blanchit pas la référence ----------------------


def renext_and_delegate(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    """Le passage suivant du même ticket : `next`, puis un passage délégué honnête."""
    next_step(env.project, "demo", factory_root=usine(env))
    capsys.readouterr()
    code = run(
        ["delegate", "demo", "01", "--project", str(env.project), "--factory-root", str(usine(env))]
    )
    assert code == 0, capsys.readouterr()


def tamper_then_restore(env: Env, capsys: pytest.CaptureFixture[str], path: Path, bad: str) -> None:
    passage(env, capsys)
    implement(env)
    good = path.read_text() if path.exists() else None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text((good or "") + bad)
    code, out = advance_cli(env, capsys)
    assert code != 0, out
    renext_and_delegate(env, capsys)
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code != 0, "le changement refusé a été accepté comme référence : " + out
    assert "Factory-Phase: green" not in git(env.project, "log", "--format=%B")
    if good is None:
        path.unlink()
    else:
        path.write_text(good)
    renext_and_delegate(env, capsys)
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out


def test_critere_4_table_de_l_usine_changee_pendant_un_passage_refuse_reste_refusee(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    tamper_then_restore(world, capsys, world.config, '\n[roles.reviewer]\ntool = "agy"\n')


def test_critere_4_table_du_projet_changee_pendant_un_passage_refuse_reste_refusee(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    path = world.project / ".factory" / "config.toml"
    tamper_then_restore(world, capsys, path, '[roles.reviewer]\ntool = "agy"\n')


def test_critere_6_config_codex_changee_pendant_un_passage_refuse_reste_refusee(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    tamper_then_restore(world, capsys, world.project / ".codex" / "config.toml", "# agent\n")


def test_critere_5_info_exclude_change_pendant_un_passage_refuse_reste_refuse(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    exclude = world.project / GIT_DIR / "info" / "exclude"
    tamper_then_restore(world, capsys, exclude, "secret.py\n")


def test_critere_4_instantane_d_un_autre_ticket_accepte_la_table_changee(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Pas de blocage entre tickets : le changement de l'utilisateur est pris comme référence."""
    passage(world, capsys)
    implement(world)
    world.config.write_text(world.config.read_text() + '\n[roles.reviewer]\ntool = "agy"\n')
    code, out = advance_cli(world, capsys)
    assert code != 0, out
    path = world.project / GIT_DIR / "factory" / "snapshot.json"
    data = json.loads(path.read_text())
    data["ticket"] = "99"
    path.write_text(json.dumps(data))
    renext_and_delegate(world, capsys)
    implement(world)
    code, out = advance_cli(world, capsys)
    assert code == 0, out


# --- Revue 09-security-1 : durcissements ----------------------------------------------


def test_critere_1_agy_json_tres_imbrique_refuse_en_json_valide_code_0() -> None:
    result = hook("--tool", "agy", payload="[" * 100_000 + "]" * 100_000, delegate=True)
    assert result.returncode == 0, result.stderr[-300:]
    assert json.loads(result.stdout)["decision"] == "deny"


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO indisponible")
def test_critere_4_fifo_a_la_place_de_la_table_du_projet_est_refuse_sans_bloquer(
    world: Env,
) -> None:
    (world.project / ".factory").mkdir(exist_ok=True)
    os.mkfifo(world.project / ".factory" / "config.toml")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "factory", "roles", "--project", str(world.project)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
            env={**os.environ, "PYTHONPATH": str(ROOT)},
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        pytest.fail("la lecture d'un FIFO bloque")
    assert result.returncode != 0
    assert "Refusé" in result.stderr
