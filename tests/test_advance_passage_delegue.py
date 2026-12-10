"""Ticket 08 (roles-multi-outils) : `factory advance` lit le passage délégué.

Seams : la CLI (`factory next`, `factory delegate`, puis `factory advance`) avec de faux
exécutables `codex` et `agy` ; `factory stats` ; `safe_io.read_json_safe` et
`conversations.load` pour le JSON profond.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git
from test_delegate import (
    FIXTURES,
    UUID,
    Env,
    agy_stream,
    assign,
    calls,
    codex_stream,
    put_fake,
    run,
)

from factory import conversations
from factory.next_step import next_step
from factory.stats import pass_stats

ROOT = Path(__file__).resolve().parent.parent
FEATURE = Path("docs/features/demo")
LIMIT_S = 20
QUOTA = "quota épuisé : attendre ou factory delegate --tool"


@pytest.fixture
def world(make_project: ProjectFactory, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Env:
    """Ticket 01 en phase `code` après un commit rouge, PATH réduit."""
    usine = tmp_path / "usine"  # usine propre : la vraie peut avoir un arbre modifié
    (usine / "agents").mkdir(parents=True)
    shutil.copy(ROOT / "agents" / "factory-developer.md", usine / "agents")
    git(usine, "init", "-q", "-b", "main")
    git(usine, "config", "user.email", "u@example.com")
    git(usine, "config", "user.name", "Usine")
    git(usine, "add", "-A")
    git(usine, "commit", "-q", "-m", "usine")
    project = make_project(T("01", status="in-progress"))
    (project / ".gitignore").write_text(".factory/\n")
    (project / "Makefile").write_text("check:\n\t@grep -q vert app.py\n")
    (project / "app.py").write_text("ETAT = 'rouge'\n")
    (project / "tests").mkdir()
    (project / "tests" / "test_app.py").write_text("def test_app():\n    assert False\n")
    state = {"feature": "demo", "tickets": {"01": {"phase": "code"}}}
    (project / FEATURE / "state.json").write_text(json.dumps(state))
    git(project, "add", "-A")
    git(
        project,
        "commit",
        "-q",
        "-m",
        "factory(01): red\n\nFactory-Agent: factory-developer\nFactory-Ticket: 01\n"
        "Factory-Feature: demo\nFactory-Phase: red",
    )
    fake_bin = tmp_path / "fakebin"
    fake_bin.mkdir()
    for name in ("git", "make", "grep"):  # le garde-fou lance `make check`
        real = shutil.which(name)
        assert real is not None
        (fake_bin / name).symlink_to(real)
    monkeypatch.setenv("PATH", str(fake_bin))
    config = Path(os.environ["XDG_CONFIG_HOME"]) / "agentic-factory" / "config.toml"
    return Env(project, fake_bin, config)


def read_json_safe(path: Path) -> object:
    # lu à l'appel : la fonction n'existe pas encore (ticket 08), mypy et la collecte doivent passer
    return importlib.import_module("factory.safe_io").__getattribute__("read_json_safe")(path)


def usine(env: Env) -> Path:
    return env.bin.parent / "usine"


def pending_path(env: Env) -> Path:
    return env.project / ".factory" / "delegate" / "pending" / "demo-01.json"


def delegate_pass(
    env: Env,
    capsys: pytest.CaptureFixture[str],
    tool: str = "codex",
    expected: int = 0,
    timeout: str = "60",
    forged: dict[str, object] | None = None,
    **cfg: object,
) -> None:
    """`next`, puis un passage délégué terminé par le code `expected`."""
    assign(env, tool, "gpt-6-sol", "--timeout-minutes", timeout)
    put_fake(env, tool, **cfg)
    if forged is not None:
        forge_pending(env, **forged)
    next_step(env.project, "demo", factory_root=usine(env))
    capsys.readouterr()
    code = run(
        ["delegate", "demo", "01", "--project", str(env.project), "--factory-root", str(usine(env))]
    )
    out = capsys.readouterr()
    assert code == expected, out.out + out.err


def implement(env: Env) -> None:
    (env.project / "app.py").write_text("ETAT = 'vert'\n")


def advance_cli(env: Env, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    capsys.readouterr()
    code = run(
        ["advance", "demo", "01", "--project", str(env.project), "--factory-root", str(usine(env))]
    )
    out = capsys.readouterr()
    return code, out.out + out.err


def last_commit(env: Env) -> str:
    return git(env.project, "log", "-1", "--format=%B")


def trailer(env: Env, name: str) -> int | None:
    found = re.search(rf"^{name}: (\d+)$", last_commit(env), re.MULTILINE)
    return int(found.group(1)) if found else None


def ticket_state(env: Env) -> dict[str, object]:
    data = json.loads((env.project / FEATURE / "state.json").read_text())
    ticket: dict[str, object] = data["tickets"]["01"]
    return ticket


def forge_pending(env: Env, **fields: object) -> None:
    """Le faux exécutable écrit un passage en attente, lié au HEAD courant, pendant son passage."""
    payload = json.dumps({"status": "ok", "tool": "codex", "n": 1, **fields})
    code = (
        "cwd = Path.cwd()\n"
        "_head = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True,\n"
        "                       text=True).stdout.strip()\n"
        "_p = cwd / '.factory' / 'delegate' / 'pending' / 'demo-01.json'\n"
        "_p.parent.mkdir(parents=True, exist_ok=True)\n"
        f"_p.write_text(json.dumps({{**json.loads({payload!r}), 'head': _head}}))\n"
    )
    script = env.bin / "codex"
    script.write_text(script.read_text().replace("cwd = Path.cwd()\n", code, 1))


def advance_child(env: Env) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "factory", "advance", "demo", "01", "--project", str(env.project)]
        + ["--factory-root", str(usine(env))],
        capture_output=True,
        text=True,
        timeout=LIMIT_S,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
    )


# --- Critère 1 : l'usage du passage entre dans le commit ----------------------------


def test_critere_1_commit_d_advance_porte_jetons_et_duree_du_passage_codex(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    delegate_pass(env, capsys, sleep=0.4, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert last_commit(env).startswith("factory(01): green")
    assert trailer(env, "Factory-Tokens") == 23097  # 23092 entrée + 5 sortie (success.jsonl)
    duration = trailer(env, "Factory-Duration-Ms")
    assert duration is not None and duration >= 400


def test_critere_1_commit_d_advance_porte_les_jetons_du_passage_agy(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    delegate_pass(env, capsys, "agy", stream=agy_stream("RAPPORT"))
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert trailer(env, "Factory-Tokens") == 14527  # total_tokens de agy success.jsonl


def test_critere_1_factory_stats_compte_jetons_et_duree_du_passage(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    delegate_pass(env, capsys, sleep=0.3, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    implement(env)
    # Le commit rouge, sans usage, compte déjà comme inconnu : on compare à l'avant.
    before = pass_stats(env.project, "demo")["factory-developer"]
    assert advance_cli(env, capsys)[0] == 0
    row = pass_stats(env.project, "demo")["factory-developer"]
    assert row.tokens - before.tokens == 23097
    assert (row.unknown_tokens, row.unknown_duration) == (
        before.unknown_tokens,
        before.unknown_duration,
    )
    assert row.duration_ms >= 300
    assert run(["stats", "demo", "--project", str(env.project)]) == 0
    assert "23097 jetons" in capsys.readouterr().out


def test_critere_1_jetons_inconnus_restent_absents_et_comptes_inconnus(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    stream = re.sub(r',"usage":\{[^}]*\}', "", codex_stream("RAPPORT"))
    assert '"usage"' not in stream
    delegate_pass(env, capsys, stream=stream, last_message="RAPPORT")
    implement(env)
    # Le commit rouge, sans usage, compte déjà comme inconnu : on compare à l'avant.
    before = pass_stats(env.project, "demo")["factory-developer"]
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert "Factory-Tokens" not in last_commit(env)
    assert trailer(env, "Factory-Duration-Ms") is not None
    row = pass_stats(env.project, "demo")["factory-developer"]
    assert (row.tokens, row.unknown_tokens) == (before.tokens, before.unknown_tokens + 1)


def test_critere_1_revue_07_1_reprise_codex_ne_compte_que_les_jetons_du_passage(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Total cumulé du fil (46285, resume.jsonl) moins le total déjà enregistré (23097)."""
    env = world
    conv = conversations.Conversation("codex", UUID, "ready", 23097)
    conversations.save(env.project, "demo", "01", "developer", conv)
    resume = (FIXTURES / "codex" / "resume.jsonl").read_text()
    delegate_pass(env, capsys, stream=resume, last_message="RAPPORT")
    assert any("resume" in [str(a) for a in c["argv"]] for c in calls(env))  # vraie reprise
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert trailer(env, "Factory-Tokens") == 46285 - 23097


# --- Critère 2 : passage interrompu = refus compté ----------------------------------


def test_critere_2_passage_en_erreur_refuse_et_compte_une_tentative_meme_si_le_garde_passe(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    delegate_pass(env, capsys, expected=1, stream="", exit=1)
    implement(env)  # le garde-fou passerait
    code, out = advance_cli(env, capsys)
    assert code == 1
    assert "passage délégué interrompu" in out
    assert ticket_state(env)["attempts"] == 1
    assert ticket_state(env)["phase"] == "code"
    assert "attempt-1" in last_commit(env)


def test_critere_2_duree_maximale_refuse_et_compte_une_tentative(
    world: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env = world
    monkeypatch.setenv("FACTORY_TESTING", "1")
    monkeypatch.setenv("FACTORY_DELEGATE_TIMEOUT_SCALE", "0.05")  # 1 minute = 3 s
    delegate_pass(env, capsys, expected=1, timeout="1", sleep=60, stream=codex_stream("TARD"))
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 1
    assert "passage délégué interrompu" in out
    assert ticket_state(env)["attempts"] == 1
    assert "attempt-1" in last_commit(env)


# --- Critère 3 : quota = refus sans commit ni tentative ------------------------------


def test_critere_3_quota_refuse_sans_commit_ni_tentative(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    quota = (FIXTURES / "codex" / "quota.jsonl").read_text()
    delegate_pass(env, capsys, expected=75, stream=quota, exit=1)
    implement(env)  # le garde-fou passerait
    before = git(env.project, "rev-parse", "HEAD")
    state_before = (env.project / FEATURE / "state.json").read_text()
    code, out = advance_cli(env, capsys)
    assert code == 1
    assert QUOTA in out
    assert git(env.project, "rev-parse", "HEAD") == before
    assert (env.project / FEATURE / "state.json").read_text() == state_before
    assert ticket_state(env).get("attempts", 0) == 0


# --- Critère 4 : lien au HEAD de l'instantané, passage de l'agent remplacé -----------


def test_critere_4_passage_en_attente_d_un_autre_head_est_ignore(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    pending = json.loads(pending_path(env).read_text())
    forged = {**pending, "head": "0" * 40, "status": "error", "tokens": 999999}
    pending_path(env).write_text(json.dumps(forged))
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert "Factory-Tokens" not in last_commit(env)
    assert ticket_state(env)["attempts"] == 0


def test_critere_4_passage_ok_de_l_agent_ne_masque_pas_un_quota_de_delegate(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    forged = dict(status="ok", tokens=999999, duration_ms=1)
    quota = (FIXTURES / "codex" / "quota.jsonl").read_text()
    delegate_pass(env, capsys, expected=75, forged=forged, stream=quota, exit=1)
    implement(env)
    before = git(env.project, "rev-parse", "HEAD")
    code, out = advance_cli(env, capsys)
    assert code == 1 and QUOTA in out
    assert git(env.project, "rev-parse", "HEAD") == before


def test_critere_4_passage_de_l_agent_est_remplace_par_celui_de_delegate(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """L'agent pose `quota` et de faux jetons ; le vrai passage réussit avec 23097 jetons."""
    env = world
    forged = dict(status="quota", tokens=999999, duration_ms=1)
    delegate_pass(
        env, capsys, forged=forged, stream=codex_stream("RAPPORT"), last_message="RAPPORT"
    )
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert trailer(env, "Factory-Tokens") == 23097
    assert trailer(env, "Factory-Duration-Ms") != 1


# --- Critère 5 : suppression après lecture --------------------------------------------


def test_critere_5_passage_en_attente_supprime_apres_un_advance_reussi(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    assert pending_path(env).is_file()
    implement(env)
    assert advance_cli(env, capsys)[0] == 0
    assert not pending_path(env).exists()


def test_critere_5_passage_en_attente_supprime_apres_un_refus_pour_interruption(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    delegate_pass(env, capsys, expected=1, stream="", exit=1)
    assert pending_path(env).is_file()
    implement(env)
    assert advance_cli(env, capsys)[0] == 1
    assert not pending_path(env).exists()


# --- Revues 07-security-1 et 07-security-2 : lecture sûre -----------------------------


def test_revue_securite_07_1_une_fifo_en_attente_ne_bloque_pas_advance(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    pending_path(env).unlink()
    os.mkfifo(pending_path(env))
    implement(env)
    done = advance_child(env)  # TimeoutExpired si advance attend sur la FIFO
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Factory-Tokens" not in last_commit(env)


def test_revue_securite_07_1_un_lien_en_attente_est_ignore(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    env = world
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    target = tmp_path / "cible.json"
    target.write_text(pending_path(env).read_text().replace('"ok"', '"quota"'))
    pending_path(env).unlink()
    pending_path(env).symlink_to(target)
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert "Factory-Tokens" not in last_commit(env)


def test_revue_securite_07_2_un_json_tres_imbrique_en_attente_ne_fait_pas_planter_advance(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    pending_path(env).write_text("[" * 500000)
    implement(env)
    done = advance_child(env)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Traceback" not in done.stderr
    assert last_commit(env).startswith("factory(01): green")


def test_revue_securite_07_2_read_json_safe_lit_un_objet_et_refuse_le_reste(
    tmp_path: Path,
) -> None:
    good = tmp_path / "bon.json"
    good.write_text('{"a": 1}')
    assert read_json_safe(good) == {"a": 1}
    for name, text in (("profond", "[" * 500000), ("casse", "{oups"), ("vide", "")):
        bad = tmp_path / f"{name}.json"
        bad.write_text(text)
        assert read_json_safe(bad) is None, name
    assert read_json_safe(tmp_path / "absent.json") is None


def test_revue_securite_07_2_conversations_load_lit_un_json_tres_imbrique_comme_vide(
    tmp_path: Path,
) -> None:
    path = tmp_path / ".factory" / "delegate" / "conversations.json"
    path.parent.mkdir(parents=True)
    path.write_text("[" * 500000)
    assert conversations.load(tmp_path, "demo", "01", "developer") is None


# --- Critère 1 (spec 8) : comptage par outil, trailer `Factory-Tool` -------------------


def tool_trailer(env: Env) -> str | None:
    found = re.search(r"^Factory-Tool: (\S+)$", last_commit(env), re.MULTILINE)
    return found.group(1) if found else None


def tool_rows(out: str) -> dict[str, str]:
    """Lignes de la section « Passages par outil » de `factory stats`, par nom d'outil."""
    section = out.split("Passages par outil", 1)[1].split("\n", 1)[1]
    rows: dict[str, str] = {}
    for line in section.splitlines():
        if not line.startswith("  ") or " : " not in line:
            break
        name, _, rest = line.strip().partition(" : ")
        rows[name] = rest
    return rows


@pytest.mark.parametrize("tool", ["codex", "agy"])
def test_critere_1_commit_d_advance_porte_le_trailer_factory_tool_de_l_outil_delegue(
    world: Env, capsys: pytest.CaptureFixture[str], tool: str
) -> None:
    env = world
    stream = codex_stream("RAPPORT") if tool == "codex" else agy_stream("RAPPORT")
    delegate_pass(env, capsys, tool, stream=stream, last_message="RAPPORT")
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert tool_trailer(env) == tool


def test_critere_1_factory_stats_donne_une_ligne_par_outil_avec_jetons_et_duree(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    code, out = advance_cli(env, capsys)  # rien n'est implémenté : refus compté, outil codex
    assert code == 1, out
    assert tool_trailer(env) == "codex"
    put_fake(env, "agy", stream=agy_stream("RAPPORT"))  # la table reste intacte : --tool
    next_step(env.project, "demo", factory_root=usine(env))
    capsys.readouterr()
    argv = ["delegate", "demo", "01", "--tool", "agy", "--project", str(env.project)]
    assert run([*argv, "--factory-root", str(usine(env))]) == 0, capsys.readouterr()
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert tool_trailer(env) == "agy"
    capsys.readouterr()
    assert run(["stats", "demo", "--project", str(env.project)]) == 0
    rows = tool_rows(capsys.readouterr().out)
    assert {"codex", "agy"} <= set(rows)
    assert "23097 jetons" in rows["codex"] and "14527" not in rows["codex"]
    assert "14527 jetons" in rows["agy"] and "23097" not in rows["agy"]
    assert re.search(r"\d+ s", rows["codex"]) and re.search(r"\d+ s", rows["agy"])


def test_critere_1_passage_sans_delegation_porte_l_outil_du_verrou(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    assert (
        run(["claim", "--tool", "claude-code", "--model", "opus", "--project", str(env.project)])
        == 0
    )
    next_step(env.project, "demo", factory_root=usine(env))
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert not pending_path(env).exists()
    assert tool_trailer(env) == "claude-code"


def test_critere_1_passage_sans_delegation_ni_verrou_n_a_pas_de_trailer_factory_tool(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    next_step(env.project, "demo", factory_root=usine(env))
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert "Factory-Tool" not in last_commit(env)


def test_critere_5_passage_en_attente_de_quota_supprime_apres_lecture(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    quota = (FIXTURES / "codex" / "quota.jsonl").read_text()
    delegate_pass(env, capsys, expected=75, stream=quota, exit=1)
    assert pending_path(env).is_file()
    assert advance_cli(env, capsys)[0] == 1
    assert not pending_path(env).exists()


# --- Revue 08-security-1 : chemin, passage posé sans délégation, refus précoce ---------


def pending_dir(env: Env) -> Path:
    return env.project / ".factory" / "delegate" / "pending"


def advance_args(env: Env, feature: str, ticket: str) -> list[str]:
    return ["advance", feature, ticket, "--project", str(env.project)] + [
        "--factory-root",
        str(usine(env)),
    ]


def test_revue_securite_08_1_advance_avec_dotdot_dans_la_feature_laisse_un_fichier_hors_projet(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    env = world
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    outside = tmp_path / "dehors"
    outside.mkdir()
    victim = outside / "foo-bar.json"
    victim.write_text("{}")
    rel = os.path.relpath(outside, pending_dir(env))
    code = run(advance_args(env, f"{rel}/foo", "bar"))
    assert code != 0, capsys.readouterr()
    assert victim.exists()


def test_revue_securite_08_1_advance_avec_dotdot_dans_le_ticket_laisse_un_fichier_hors_projet(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    env = world
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    outside = tmp_path / "dehors"
    outside.mkdir()
    victim = outside / "foo-bar.json"
    victim.write_text("{}")
    (pending_dir(env) / "demo-x").mkdir()
    rel = os.path.relpath(outside, pending_dir(env))
    code = run(advance_args(env, "demo", f"x/../{rel}/foo-bar"))
    assert code != 0, capsys.readouterr()
    assert victim.exists()


def test_revue_securite_08_1_passage_quota_pose_sans_delegate_compte_une_tentative(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    next_step(env.project, "demo", factory_root=usine(env))
    head = git(env.project, "rev-parse", "HEAD").strip()
    pending_dir(env).mkdir(parents=True)
    pending_path(env).write_text(json.dumps({"head": head, "status": "quota", "tool": "codex"}))
    code, out = advance_cli(env, capsys)  # rien n'est implémenté : le garde-fou échoue
    assert code == 1
    assert QUOTA not in out
    assert ticket_state(env)["attempts"] == 1
    assert "attempt-1" in last_commit(env)


def test_revue_08_1_refus_precoce_ne_perd_pas_le_passage_interrompu(
    world: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    env = world
    monkeypatch.setenv("FACTORY_TESTING", "1")
    monkeypatch.setenv("FACTORY_DELEGATE_TIMEOUT_SCALE", "0.05")
    delegate_pass(env, capsys, expected=1, timeout="1", sleep=60, stream=codex_stream("TARD"))
    implement(env)
    (ticket_file,) = (env.project / FEATURE / "tickets").glob("01-*.md")
    original = ticket_file.read_text()
    ticket_file.write_text(original.replace("Status: in-progress", "Status: done"))
    code, out = advance_cli(env, capsys)
    assert code == 1 and "incohérent" in out
    ticket_file.write_text(original)
    code, out = advance_cli(env, capsys)
    assert code == 1
    assert "passage délégué interrompu" in out


@pytest.mark.parametrize("kind", ["lien", "fichier"])
def test_revue_08_1_delegate_refuse_un_pending_qui_est_un_lien_ou_un_fichier(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path, kind: str
) -> None:
    env = world
    assign(env, "codex", "gpt-6-sol", "--timeout-minutes", "60")
    put_fake(env, "codex", stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    next_step(env.project, "demo", factory_root=usine(env))
    pending_dir(env).parent.mkdir(parents=True, exist_ok=True)
    if kind == "lien":
        (tmp_path / "ailleurs").mkdir()
        pending_dir(env).symlink_to(tmp_path / "ailleurs")
    else:
        pending_dir(env).write_text("x")
    capsys.readouterr()
    code = run(
        ["delegate", "demo", "01", "--project", str(env.project)]
        + ["--factory-root", str(usine(env))]
    )
    assert code != 0, capsys.readouterr()
    assert not (tmp_path / "ailleurs" / "demo-01.json").exists()
    assert calls(env) == []


def test_revue_08_1_un_dossier_a_la_place_du_passage_en_attente_ne_fait_pas_planter_advance(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    pending_path(env).unlink()
    pending_path(env).mkdir()
    implement(env)
    done = advance_child(env)
    assert "Traceback" not in done.stderr, done.stderr
    assert done.returncode == 1
    assert "passage délégué interrompu" in done.stdout + done.stderr


@pytest.mark.parametrize("special", ["final", "mockup"])
def test_revue_08_2_advance_avec_dotdot_et_ticket_special_laisse_un_fichier_hors_projet(
    special: str, world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    env = world
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    outside = tmp_path / "dehors"
    outside.mkdir()
    victim = outside / f"foo-{special}.json"
    victim.write_text("{}")
    rel = os.path.relpath(outside, pending_dir(env))
    run(advance_args(env, f"{rel}/foo", special))
    assert victim.exists()


# --- Revue de sécurité 08-2 : interruption du parent, lien `pending` --------------------


def forge_then_kill_parent(env: Env, sig: str) -> None:
    """Le faux exécutable forge un `quota` au bon `n`, puis tue `factory delegate`."""
    forge_pending(env, status="quota", n=1)
    script = env.bin / "codex"
    kill = f"import signal\nos.kill(os.getppid(), signal.{sig})\ntime.sleep(0.5)\n"
    script.write_text(script.read_text().replace("lock_file = ", kill + "lock_file = ", 1))


def delegate_child(env: Env) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "factory", "delegate", "demo", "01", "--project", str(env.project)]
        + ["--factory-root", str(usine(env))],
        capture_output=True,
        text=True,
        timeout=LIMIT_S,
        env={**os.environ, "PYTHONPATH": str(ROOT)},
    )


@pytest.mark.parametrize("sig", ["SIGTERM", "SIGKILL"])
def test_revue_securite_08_2_un_quota_forge_puis_le_parent_tue_compte_une_tentative(
    sig: str, world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    assign(env, "codex", "gpt-6-sol", "--timeout-minutes", "60")
    put_fake(env, "codex", stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    forge_then_kill_parent(env, sig)
    next_step(env.project, "demo", factory_root=usine(env))
    capsys.readouterr()
    assert delegate_child(env).returncode != 0
    code, out = advance_cli(env, capsys)  # rien n'est implémenté : le garde-fou échoue
    assert code == 1
    assert QUOTA not in out
    assert ticket_state(env)["attempts"] == 1


def test_revue_securite_08_2_un_dossier_pending_lien_sur_un_passage_non_delegue_est_ignore(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    env = world
    next_step(env.project, "demo", factory_root=usine(env))
    victim_dir = tmp_path / "ailleurs"
    victim_dir.mkdir()
    victim = victim_dir / "demo-01.json"
    victim.write_text("{}")
    pending_dir(env).parent.mkdir(parents=True, exist_ok=True)
    pending_dir(env).symlink_to(victim_dir)
    advance_cli(env, capsys)
    assert victim.exists()


@pytest.mark.parametrize("forge", [True, False])
def test_revue_securite_08_2_un_parent_tue_est_un_passage_interrompu_meme_si_le_garde_passe(
    forge: bool, world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    assign(env, "codex", "gpt-6-sol", "--timeout-minutes", "60")
    put_fake(env, "codex", stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    forge_then_kill_parent(env, "SIGKILL")
    if not forge:  # le faux exécutable ne pose rien : on retire la forge, on garde le kill
        script = env.bin / "codex"
        text = script.read_text()
        start = text.index("_head = ")
        end = text.index("import signal")
        script.write_text(text[:start] + text[end:])
    next_step(env.project, "demo", factory_root=usine(env))
    capsys.readouterr()
    assert delegate_child(env).returncode != 0
    assert pending_path(env).exists() == forge
    implement(env)  # le garde-fou passerait
    code, out = advance_cli(env, capsys)
    assert code == 1
    assert "passage délégué interrompu" in out
    assert ticket_state(env)["attempts"] == 1


def test_revue_08_4_un_quota_reel_puis_un_second_passage_tue_compte_une_tentative(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Critère 3 et C12 : `mark_delegated` remet le statut du quota à `None` au passage suivant."""
    env = world
    quota = (FIXTURES / "codex" / "quota.jsonl").read_text()
    delegate_pass(env, capsys, expected=75, stream=quota, exit=1)
    put_fake(env, "codex", stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    forge_then_kill_parent(env, "SIGKILL")
    assert delegate_child(env).returncode != 0
    code, out = advance_cli(env, capsys)  # rien n'est implémenté : le garde-fou échoue
    assert code == 1
    assert QUOTA not in out
    assert ticket_state(env)["attempts"] == 1


# --- Revue de sécurité 08-3 : un faux quota ne contourne pas le plafond ---------------------

FREE_QUOTAS = 3  # refus « quota » sans tentative, avant que le suivant ne compte


def agent_delegates_quota(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    """Passage non délégué : l'agent lance lui-même `factory delegate --tool codex` (faux quota)."""
    quota = (FIXTURES / "codex" / "quota.jsonl").read_text()
    put_fake(env, "codex", stream=quota, exit=1)
    capsys.readouterr()
    args = ["delegate", "demo", "01", "--tool", "codex", "--project", str(env.project)]
    assert run(args + ["--factory-root", str(usine(env))]) == 75, capsys.readouterr()


def quota_refusals(env: Env) -> int:
    """Compteur de refus « quota » : fichier protégé de l'usine, clé `demo/01`."""
    path = env.project / ".git" / "factory" / "quota_refusals.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    return int(data.get("demo/01", 0))


def test_revue_securite_08_3_scenario_a_trois_quotas_poses_par_l_agent_sont_refuses_le_4e_compte(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    next_step(env.project, "demo", factory_root=usine(env))
    for _ in range(FREE_QUOTAS):
        agent_delegates_quota(env, capsys)
        code, out = advance_cli(env, capsys)  # rien n'est implémenté : le garde-fou échoue
        assert code == 1 and QUOTA in out
        assert "attempts" not in ticket_state(env)
    agent_delegates_quota(env, capsys)
    code, out = advance_cli(env, capsys)
    assert code == 1
    assert QUOTA not in out
    assert ticket_state(env)["attempts"] == 1


def test_revue_securite_08_3_le_compteur_de_quotas_est_ecrit_dans_git_factory_quota_refusals_json(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Le compteur `quota_refusals` du ticket suit les refus « quota » sans tentative."""
    env = world
    next_step(env.project, "demo", factory_root=usine(env))
    for expected in (1, 2):
        agent_delegates_quota(env, capsys)
        advance_cli(env, capsys)
        assert quota_refusals(env) == expected


def test_revue_securite_08_3_un_quota_reel_puis_un_passage_accepte_remet_le_compteur_a_zero(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Remise à zéro à l'`advance` qui accepte le passage (le garde-fou passe), pas avant."""
    env = world
    quota = (FIXTURES / "codex" / "quota.jsonl").read_text()
    delegate_pass(env, capsys, expected=75, stream=quota, exit=1)
    code, out = advance_cli(env, capsys)
    assert code == 1 and QUOTA in out
    assert quota_refusals(env) == 1
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    implement(env)
    code, out = advance_cli(env, capsys)
    assert code == 0, out
    assert quota_refusals(env) == 0


def test_revue_securite_08_3_une_tentative_comptee_remet_le_compteur_a_zero(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    next_step(env.project, "demo", factory_root=usine(env))
    for _ in range(FREE_QUOTAS + 1):
        agent_delegates_quota(env, capsys)
        advance_cli(env, capsys)
    assert ticket_state(env)["attempts"] == 1
    assert quota_refusals(env) == 0
    next_step(env.project, "demo", factory_root=usine(env))  # le commit a changé HEAD
    agent_delegates_quota(env, capsys)
    code, out = advance_cli(env, capsys)
    assert code == 1 and QUOTA in out  # le plafond repart de zéro
    assert ticket_state(env)["attempts"] == 1


def test_revue_securite_08_3_scenario_b_un_delegate_imbrique_est_refuse_et_ne_lance_pas_l_outil(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    assign(env, "codex", "gpt-6-sol", "--timeout-minutes", "60")
    put_fake(env, "codex", stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    put_fake(env, "agy", stream=agy_stream("RAPPORT"))
    nested = [sys.executable, "-m", "factory", "delegate", "demo", "01", "--tool", "agy"]
    nested += ["--project", str(env.project), "--factory-root", str(usine(env))]
    code = (
        "cwd = Path.cwd()\n"
        f"_r = subprocess.run({nested!r}, capture_output=True, text=True,\n"
        f"                    env={{**os.environ, 'PYTHONPATH': {str(ROOT)!r}}})\n"
        f"Path({str(env.bin / 'nested.rc')!r}).write_text(str(_r.returncode))\n"
    )
    script = env.bin / "codex"
    script.write_text(script.read_text().replace("cwd = Path.cwd()\n", code, 1))
    next_step(env.project, "demo", factory_root=usine(env))
    capsys.readouterr()
    assert delegate_child(env).returncode == 0
    assert (env.bin / "nested.rc").read_text() == "1"
    assert [c for c in calls(env) if c["tool"] == "agy"] == []


def test_critere_2_le_4e_quota_compte_une_tentative_et_nomme_le_plafond(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Critère 2 (revue 08-6) : la sortie d'`advance` donne la raison du refus compté."""
    env = world
    next_step(env.project, "demo", factory_root=usine(env))
    for _ in range(FREE_QUOTAS):
        agent_delegates_quota(env, capsys)
        advance_cli(env, capsys)
    agent_delegates_quota(env, capsys)
    code, out = advance_cli(env, capsys)
    assert code == 1
    assert "plafond de 3 refus quota sans tentative atteint" in out
    assert ticket_state(env)["attempts"] == 1


def test_critere_2_un_quota_sous_le_plafond_ne_nomme_pas_le_plafond(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    env = world
    next_step(env.project, "demo", factory_root=usine(env))
    agent_delegates_quota(env, capsys)
    code, out = advance_cli(env, capsys)
    assert code == 1 and QUOTA in out
    assert "plafond" not in out
