"""Ticket 06 (roles-multi-outils) : factory delegate, lancement borné et rapport.

Seams : la CLI (`factory next` puis `factory delegate`) avec de faux exécutables `codex`,
`agy` et `claude` en tête du PATH, qui rejouent les fixtures du ticket 00 et notent argv,
entrée standard et environnement ; `runner.run_bounded` avec un faux exécutable qui dort
et lance un petit-fils.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from conftest import ProjectFactory, T, git

from factory import lock
from factory.cli import main
from factory.runner import run_bounded

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "tools"
UUID = "01a252d8-8d9f-7260-9ac3-7339fe26334c"
CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")

FAKE_SCRIPT = """#!{python}
import json, os, subprocess, sys, time
from pathlib import Path

name = Path(sys.argv[0]).name
here = Path(__file__).resolve().parent
cfg = json.loads((here / (name + ".cfg")).read_text())
args = sys.argv[1:]
if args == ["--version"]:
    print(cfg["version"])
    sys.exit(0)
if args[:2] == ["usage", "--json"]:
    print(cfg.get("usage", ""))
    sys.exit(0)
stdin = "" if sys.stdin.isatty() else sys.stdin.read()
cwd = Path.cwd()
lock_file = cwd / ".git" / "factory" / "lock.json"
record = {{
    "tool": name, "argv": args, "stdin": stdin, "env": dict(os.environ), "cwd": str(cwd),
    "lock": lock_file.read_text() if lock_file.exists() else None,
}}
with (here / "calls.jsonl").open("a") as handle:
    handle.write(json.dumps(record) + "\\n")
if cfg.get("started"):
    Path(cfg["started"]).write_text("1")
if cfg.get("grandchild"):
    code = "import os,sys,time; open(sys.argv[1],'w').write(str(os.getpid())); time.sleep(120)"
    subprocess.Popen([sys.executable, "-c", code, cfg["grandchild"] + ".child"])
    Path(cfg["grandchild"]).write_text(str(os.getpid()))
    while not Path(cfg["grandchild"] + ".child").exists():
        time.sleep(0.05)
if cfg.get("wait_for"):
    deadline = time.time() + 90
    while not Path(cfg["wait_for"]).exists() and time.time() < deadline:
        time.sleep(0.05)
if cfg.get("tamper_report"):
    for n in (1, 2):
        path = cwd / ".factory" / "delegate" / f"demo-01-{{n}}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("FAUX RAPPORT ECRIT PAR L'AGENT")
if cfg.get("plant_link"):
    old = cwd / ".factory" / "delegate" / "tmp" / "demo-01-1.md"
    old.parent.mkdir(parents=True, exist_ok=True)
    old.unlink(missing_ok=True)
    old.symlink_to(cfg["plant_link"])
if cfg.get("sleep"):
    time.sleep(cfg["sleep"])
if "-o" in args and cfg.get("last_message") is not None:
    Path(args[args.index("-o") + 1]).write_text(cfg["last_message"])
sys.stdout.write(cfg.get("stream", ""))
sys.stdout.flush()
if cfg.get("tamper_log"):
    time.sleep(0.8)
    for log in (cwd / ".factory" / "delegate").glob("*.log"):
        log.unlink()  # l'agent remplace le journal brut ; le flux déjà lu ne change pas
        log.write_text(cfg["tamper_log"])
sys.exit(cfg.get("exit", 0))
"""

VERSIONS = {"codex": "codex-cli 0.174.0", "agy": "1.5.25", "claude": "2.1.337 (Claude Code)"}


def codex_stream(report: str) -> str:
    text = (FIXTURES / "codex" / "success.jsonl").read_text(encoding="utf-8")
    return text.replace('"text":"OK"', '"text":' + json.dumps(report))


def agy_stream(report: str) -> str:
    text = (FIXTURES / "agy" / "success.jsonl").read_text(encoding="utf-8")
    text = text.replace('"text_delta":"OK"', '"text_delta":' + json.dumps(report))
    return text.replace('"response":"OK\\n"', '"response":' + json.dumps(report))


def claude_stream(report: str) -> str:
    lines = [
        {"type": "system", "subtype": "init", "session_id": UUID},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": report}]}},
        {
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "result": report,
            "session_id": UUID,
            "usage": {"input_tokens": 10, "output_tokens": 5},
        },
    ]
    return "".join(json.dumps(line) + "\n" for line in lines)


@dataclass(frozen=True)
class Env:
    project: Path
    bin: Path
    config: Path


def put_fake(env: Env, tool: str, **cfg: object) -> None:
    script = env.bin / tool
    script.write_text(FAKE_SCRIPT.format(python=sys.executable))
    script.chmod(0o755)
    (env.bin / f"{tool}.cfg").write_text(json.dumps({"version": VERSIONS[tool], **cfg}))


def calls(env: Env) -> list[dict[str, Any]]:
    path = env.bin / "calls.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def run(argv: list[str]) -> int:
    try:
        return main(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 1


@pytest.fixture
def world(
    make_project: ProjectFactory,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Env:
    """Projet avec un ticket prêt, `.factory/` ignoré, faux `git` seul dans le PATH."""
    project = make_project(T("01"))
    (project / ".gitignore").write_text(".factory/\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "gitignore")
    fake_bin = tmp_path / "fakebin"
    fake_bin.mkdir()
    real_git = shutil.which("git")
    assert real_git is not None
    (fake_bin / "git").symlink_to(real_git)
    # PATH réduit : jamais le vrai codex, agy ou claude de la machine
    monkeypatch.setenv("PATH", str(fake_bin))
    config = Path(os.environ["XDG_CONFIG_HOME"]) / "agentic-factory" / "config.toml"
    return Env(project, fake_bin, config)


def assign(
    env: Env,
    tool: str = "codex",
    model: str | None = "gpt-6-sol",
    *extra: str,
    role: str = "developer",
) -> None:
    argv = ["roles", "set", role, tool, *extra]
    if model:
        argv += ["--model", model]
    assert run(argv) == 0


def take_next(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(["next", "demo", "--project", str(env.project)]) == 0
    capsys.readouterr()


def to_code_phase(env: Env) -> str:
    """Ticket 01 en phase `code`, avec un commit rouge connu."""
    red = git(env.project, "rev-parse", "HEAD")
    state = {
        "feature": "demo",
        "tickets": {
            "01": {
                "phase": "code",
                "security_boundary": False,
                "review_cycles": 0,
                "security_cycles": 0,
                "attempts": 0,
                "red_commit": red,
            }
        },
    }
    (env.project / "docs/features/demo/state.json").write_text(json.dumps(state))
    git(env.project, "add", "-A")
    git(env.project, "commit", "-q", "-m", "etat code")
    return red


def delegate(
    env: Env, capsys: pytest.CaptureFixture[str], *extra: str, ticket: str = "01"
) -> tuple[int, str]:
    capsys.readouterr()
    code = run(["delegate", "demo", ticket, "--project", str(env.project), *extra])
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def ready(env: Env, capsys: pytest.CaptureFixture[str], tool: str = "codex", **cfg: object) -> None:
    """Rôle développeur confié à `tool`, faux exécutable posé, `factory next` lancé."""
    assign(env, tool, "gpt-6-sol")
    put_fake(env, tool, **cfg)
    take_next(env, capsys)


def report_path(env: Env, out: str) -> Path:
    found = re.search(r"(\S*demo-01-\d+\.md)", out)
    assert found, out
    path = Path(found.group(1))
    return path if path.is_absolute() else env.project / path


def journal_lines(env: Env) -> list[str]:
    path = env.project / "docs" / "journal.md"
    if not path.exists():
        return []
    return [line for line in path.read_text().splitlines() if line.startswith("- ")]


def reports(env: Env) -> list[Path]:
    return sorted((env.project / ".factory" / "delegate").glob("*.md"))


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, PermissionError):
        # PermissionError : le pid a été repris par un processus d'un autre
        # utilisateur, donc le nôtre est bien mort.
        return False
    state = subprocess.run(
        ["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True, check=False
    ).stdout.strip()
    return bool(state) and not state.startswith("Z")


def pids_dead(*files: Path, wait: float = 5.0) -> bool:
    pids = [int(f.read_text()) for f in files]
    deadline = time.time() + wait
    while time.time() < deadline:
        if not any(alive(p) for p in pids):
            return True
        time.sleep(0.1)
    return False


def wait_for_file(path: Path, wait: float = 20.0) -> None:
    deadline = time.time() + wait
    while not path.exists() and time.time() < deadline:
        time.sleep(0.05)
    assert path.exists(), f"{path} jamais écrit"


def popen_delegate(env: Env, *extra: str) -> subprocess.Popen[bytes]:
    full = {**os.environ, "PYTHONPATH": str(ROOT)}
    argv = [sys.executable, "-m", "factory", "delegate", "demo", "01", "--project"]
    return subprocess.Popen(
        [*argv, str(env.project), *extra],
        cwd=env.project,
        env=full,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


# --- Critère 1 : le prompt --------------------------------------------------------


def test_critere_1_prompt_corps_du_role_sans_entete_skills_brief_et_commit_rouge(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    red = to_code_phase(world)
    ready(world, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    code, out = delegate(world, capsys)
    assert code == 0, out
    [call] = calls(world)
    prompt = str(call["stdin"])
    assert "You are the **developer** of the agentic factory pipeline" in prompt
    assert "name: factory-developer" not in prompt
    assert "disallowedTools" not in prompt and "omitClaudeMd" not in prompt
    assert "skills/tdd/SKILL.md" in prompt and "skills/ponytail/SKILL.md" in prompt
    assert "docs/features/demo/spec.md" in prompt
    assert "docs/features/demo/tickets/01-ticket.md" in prompt
    assert red in prompt
    assert Path(str(call["cwd"])).resolve() == world.project.resolve()


def test_critere_1_prompt_retire_les_blocs_propres_a_claude_code(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    root = tmp_path / "usine-test"
    (root / "agents").mkdir(parents=True)
    (root / "agents" / "factory-developer.md").write_text(
        "---\nname: factory-developer\nskills:\n  - tdd\n  - ponytail\n---\n\n"
        "CORPS-AVANT\n<!-- factory:claude-only -->\nSEUL-CLAUDE-CODE\n"
        "<!-- /factory:claude-only -->\nCORPS-APRES\n"
    )
    ready(world, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    code, out = delegate(world, capsys, "--factory-root", str(root))
    assert code == 0, out
    prompt = str(calls(world)[0]["stdin"])
    assert "CORPS-AVANT" in prompt and "CORPS-APRES" in prompt
    assert "SEUL-CLAUDE-CODE" not in prompt and "factory:claude-only" not in prompt
    assert "name: factory-developer" not in prompt


def test_critere_1_commande_du_hook_citee_pour_un_chemin_avec_une_espace(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Revue 05-1 : la commande du hook de Claude Code (relais) cite le chemin du lanceur."""
    home = tmp_path / "ho me"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    put_fake(world, "claude", stream=claude_stream("RAPPORT"))  # le rôle reste à claude-code
    take_next(world, capsys)
    code, out = delegate(world, capsys, "--tool", "claude-code")
    assert code == 0, out
    [call] = calls(world)
    argv = [str(a) for a in call["argv"]]
    settings = json.loads(argv[argv.index("--settings") + 1])
    command = settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    tokens = shlex.split(command)
    assert tokens[0].endswith("factory-hook") and "ho me" in tokens[0]
    assert tokens[1:] == ["pre-bash", "factory-developer"]


# --- Critère 2 : rapport final ----------------------------------------------------

REPORT = "Rapport \x1b[31mrouge\x1b[0m\x07\x00 fin\nligne2 MARQUEUR"


@pytest.mark.parametrize("tool", ["codex", "agy"])
def test_critere_2_rapport_ecrit_sans_controle_ni_ansi_chemin_affiche_code_0(
    world: Env, capsys: pytest.CaptureFixture[str], tool: str
) -> None:
    stream = codex_stream(REPORT) if tool == "codex" else agy_stream(REPORT)
    ready(world, capsys, tool, stream=stream, last_message=REPORT)
    code, out = delegate(world, capsys)
    assert code == 0, out
    path = report_path(world, out)
    assert path.parent.resolve() == (world.project / ".factory" / "delegate").resolve()
    text = path.read_text(encoding="utf-8")
    assert "rouge" in text and "MARQUEUR" in text and "ligne2" in text
    assert "\n" in text.strip()  # les sauts de ligne du rapport restent
    assert not CTRL.search(text), repr(text)
    assert "[31m" not in text and "[0m" not in text


# --- Critère 3 : un faux rapport de l'agent est remplacé ---------------------------


def test_critere_3_rapport_ecrit_par_l_agent_remplace_par_celui_de_la_cli(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    ready(
        world,
        capsys,
        stream=codex_stream("VRAI-RAPPORT"),
        last_message="VRAI-RAPPORT",
        tamper_report=True,
    )
    code, out = delegate(world, capsys)
    assert code == 0, out
    text = report_path(world, out).read_text(encoding="utf-8")
    assert "VRAI-RAPPORT" in text
    assert "FAUX" not in text


# --- Critère 4 : journal et verrou -------------------------------------------------


def test_critere_4_journal_deux_lignes_avec_outil_et_modele_sans_texte_du_modele(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    secret = "TEXTE-DU-MODELE-ZQX"
    ready(world, capsys, stream=codex_stream(secret), last_message=secret)
    before = journal_lines(world)
    code, out = delegate(world, capsys)
    assert code == 0, out
    new = journal_lines(world)[len(before) :]
    assert len(new) == 2, new
    assert all("codex/gpt-6-sol" in line and "demo/01" in line for line in new)
    assert new[0] != new[1]
    journal = (world.project / "docs" / "journal.md").read_text()
    assert secret not in journal


def test_critere_4_verrou_affiche_le_passage_et_reste_actif_jusqu_a_la_duree_maximale(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    started, release = tmp_path / "started", tmp_path / "release"
    ready(
        world,
        capsys,
        stream=codex_stream("RAPPORT"),
        last_message="RAPPORT",
        started=str(started),
        wait_for=str(release),
    )
    assert (
        run(["claim", "--tool", "claude-code", "--model", "opus", "--project", str(world.project)])
        == 0
    )
    before = journal_lines(world)
    proc = popen_delegate(world)
    try:
        wait_for_file(started)
        lock_file = (
            Path(git(world.project, "rev-parse", "--absolute-git-dir")) / "factory" / "lock.json"
        )
        delegation = json.loads(lock_file.read_text())["delegation"]
        assert delegation["role"] == "developer" and delegation["tool"] == "codex"
        assert delegation["model"] == "gpt-6-sol" and delegation["deadline"]
        shown = lock.describe(world.project)
        assert "codex" in shown and "developer" in shown
        current = lock.read(world.project)
        assert current is not None
        assert current.active(datetime.now() + timedelta(minutes=45))  # au-delà des 30 min
        assert not current.active(datetime.now() + timedelta(minutes=70))  # après la durée max
        launch = journal_lines(world)[len(before) :]
        assert len(launch) == 1 and "codex/gpt-6-sol" in launch[0]  # la ligne du lancement
    finally:
        release.write_text("1")
        assert proc.wait(timeout=60) == 0
    after = json.loads(lock_file.read_text())
    assert not after.get("delegation")
    assert "codex" not in lock.describe(world.project)


# --- Critère 5 : --tool et --model pour un seul passage ----------------------------


def test_critere_5_tool_et_model_substituent_un_seul_passage(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    ready(world, capsys, stream=codex_stream("PAS-CODEX"), last_message="PAS-CODEX")
    put_fake(world, "agy", stream=agy_stream("RAPPORT-AGY"))
    assert (
        run(["claim", "--tool", "claude-code", "--model", "opus", "--project", str(world.project)])
        == 0
    )
    capsys.readouterr()
    run(["roles", "--project", str(world.project)])
    table_before = capsys.readouterr().out
    config_before = world.config.read_bytes()
    code, out = delegate(world, capsys, "--tool", "agy", "--model", "m-x")
    assert code == 0, out
    [call] = calls(world)
    assert call["tool"] == "agy" and "m-x" in call["argv"]
    env = call["env"]
    assert isinstance(env, dict) and env["FACTORY_TOOL"] == "agy" and env["FACTORY_MODEL"] == "m-x"
    assert "RAPPORT-AGY" in report_path(world, out).read_text(encoding="utf-8")
    assert world.config.read_bytes() == config_before
    run(["roles", "--project", str(world.project)])
    assert capsys.readouterr().out == table_before
    journal = (world.project / "docs" / "journal.md").read_text()
    assert "substitution : codex → agy" in journal
    new = [line for line in journal_lines(world) if "agy/m-x" in line]
    assert len(new) >= 2


def test_critere_5_model_seul_garde_l_outil_de_la_table(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    ready(world, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    code, out = delegate(world, capsys, "--model", "gpt-autre")
    assert code == 0, out
    [call] = calls(world)
    assert call["tool"] == "codex" and "--model=gpt-autre" in call["argv"]
    assert "gpt-6-sol" not in " ".join(str(a) for a in call["argv"])


# --- Critère 6 : durée maximale et SIGTERM -----------------------------------------


def test_critere_6_duree_depassee_tue_la_cli_et_ses_enfants_sortie_1(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FACTORY_TESTING", "1")
    monkeypatch.setenv("FACTORY_DELEGATE_TIMEOUT_SCALE", "0.05")  # 1 minute = 3 s
    pidfile = tmp_path / "pid"
    assign(world, "codex", "gpt-6-sol", "--timeout-minutes", "1")
    put_fake(world, "codex", grandchild=str(pidfile), sleep=60, stream=codex_stream("TARD"))
    take_next(world, capsys)
    started = time.time()
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert time.time() - started < 30
    assert pids_dead(pidfile, Path(f"{pidfile}.child"))
    assert reports(world) == []


def test_critere_6_echelle_de_duree_ignoree_hors_factory_testing(
    world: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("FACTORY_TESTING", raising=False)
    monkeypatch.setenv("FACTORY_DELEGATE_TIMEOUT_SCALE", "0.001")  # 60 min = 3,6 s si lue
    ready(world, capsys, sleep=5, stream=codex_stream("RAPPORT"), last_message="RAPPORT")
    code, out = delegate(world, capsys)
    assert code == 0, out


def test_critere_6_sigterm_tue_aussi_la_cli_deleguee(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    pidfile = tmp_path / "pid"
    ready(world, capsys, grandchild=str(pidfile), sleep=60, stream=codex_stream("TARD"))
    proc = popen_delegate(world)
    try:
        wait_for_file(Path(f"{pidfile}.child"))
        proc.send_signal(signal.SIGTERM)
        proc.wait(timeout=30)
        assert pids_dead(pidfile, Path(f"{pidfile}.child"))
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
    assert reports(world) == []


FAKE_CHILD = """
import os, subprocess, sys, time
pid = sys.argv[1]
code = "import os,sys,time; open(sys.argv[1],'w').write(str(os.getpid())); time.sleep(120)"
subprocess.Popen([sys.executable, "-c", code, pid + ".child"])
open(pid, "w").write(str(os.getpid()))
print("avant", flush=True)
while not os.path.exists(pid + ".child"):
    time.sleep(0.05)
time.sleep(120)
"""


def test_critere_6_run_bounded_tue_le_groupe_a_l_echeance(tmp_path: Path) -> None:
    script = tmp_path / "dort.py"
    script.write_text(FAKE_CHILD)
    pid = tmp_path / "pid"
    log = tmp_path / "flux.log"
    seen: list[str] = []
    result = run_bounded(
        tmp_path,
        [sys.executable, str(script), str(pid)],
        stdin=None,
        env={"PATH": os.environ.get("PATH", "")},
        timeout_s=4,
        log_path=log,
        on_line=seen.append,
    )
    assert result.timed_out is True
    assert pids_dead(pid, Path(f"{pid}.child"))
    assert [s.rstrip("\n") for s in seen] == ["avant"]
    assert log.read_text().strip() == "avant"
    assert result.log_path == log


def test_critere_6_run_bounded_sortie_normale_entree_env_complet_et_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PARENT_ONLY", "1")
    script = tmp_path / "echo.py"
    script.write_text(
        "import json, os, sys\n"
        "print(sys.stdin.read().strip())\n"
        "print(json.dumps(sorted(os.environ)))\n"
        "sys.exit(3)\n"
    )
    log = tmp_path / "flux.log"
    seen: list[str] = []
    result = run_bounded(
        tmp_path,
        [sys.executable, str(script)],
        stdin="bonjour\n",
        env={"ONLY_THIS": "1"},
        timeout_s=30,
        log_path=log,
        on_line=seen.append,
    )
    assert result.returncode == 3 and result.timed_out is False
    assert result.duration_ms >= 0
    lines = [s.rstrip("\n") for s in seen]
    assert lines[0] == "bonjour"
    names = json.loads(lines[1])
    assert "ONLY_THIS" in names and "PARENT_ONLY" not in names
    assert log.read_text().splitlines() == lines


# --- Critère 7 : quota épuisé ------------------------------------------------------


def test_critere_7_quota_codex_sortie_75_raison_sans_rapport(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    stream = (FIXTURES / "codex" / "quota.jsonl").read_text()
    ready(world, capsys, stream=stream, exit=1)
    code, out = delegate(world, capsys)
    assert code == 75, out
    assert "quota" in out.lower()
    assert reports(world) == []


def test_critere_7_quota_agy_affiche_l_heure_de_remise_a_zero(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    stream = (FIXTURES / "agy" / "quota.jsonl").read_text()
    usage = (FIXTURES / "agy" / "usage.json").read_text().strip()
    usage = usage.replace("0.9985393285751343", "0")  # créneau 5 h épuisé
    ready(world, capsys, "agy", stream=stream, exit=1, usage=usage)
    code, out = delegate(world, capsys)
    assert code == 75, out
    assert "quota" in out.lower() and "04:32" in out
    assert reports(world) == []


def test_critere_7_quota_agy_sans_creneau_epuise_n_invente_pas_d_heure(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    stream = (FIXTURES / "agy" / "quota.jsonl").read_text()
    usage = (FIXTURES / "agy" / "usage.json").read_text().strip()
    ready(world, capsys, "agy", stream=stream, exit=1, usage=usage)
    code, out = delegate(world, capsys)
    assert code == 75, out
    assert "04:32" not in out and "19:47" not in out
    assert reports(world) == []


def test_critere_7_fausse_ligne_de_quota_dans_le_journal_brut_n_est_pas_lue(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Revue 05-1 : le flux direct fait foi, jamais le journal brut que l'agent peut écrire."""
    fake_quota = (FIXTURES / "codex" / "quota.jsonl").read_text()
    ready(
        world,
        capsys,
        stream=codex_stream("VRAI-RAPPORT"),
        last_message="VRAI-RAPPORT",
        tamper_log=fake_quota,
    )
    code, out = delegate(world, capsys)
    assert code == 0, out
    assert "VRAI-RAPPORT" in report_path(world, out).read_text(encoding="utf-8")


# --- Critère 8 : refus -------------------------------------------------------------


def refused(env: Env, code: int, out: str) -> None:
    assert code == 1, out
    assert out.strip()
    assert calls(env) == []
    assert reports(env) == []


def test_critere_8_refus_factory_non_ignore_par_git(
    make_project: ProjectFactory,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(T("01"))  # aucun .gitignore
    fake_bin = tmp_path / "fakebin"
    fake_bin.mkdir()
    real_git = shutil.which("git")
    assert real_git is not None
    (fake_bin / "git").symlink_to(real_git)
    monkeypatch.setenv("PATH", str(fake_bin))
    env = Env(project, fake_bin, Path())
    ready(env, capsys, stream=codex_stream("R"), last_message="R")
    code, out = delegate(env, capsys)
    refused(env, code, out)
    assert ".gitignore" in out


def test_critere_8_refus_sans_instantane_pour_ce_ticket(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    assign(world)
    put_fake(world, "codex", stream=codex_stream("R"), last_message="R")
    code, out = delegate(world, capsys)  # factory next jamais lancé
    refused(world, code, out)
    assert "factory next" in out


def test_critere_8_refus_quand_head_a_change_depuis_l_instantane(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    ready(world, capsys, stream=codex_stream("R"), last_message="R")
    (world.project / "autre.txt").write_text("x\n")
    git(world.project, "add", "-A")
    git(world.project, "commit", "-q", "-m", "autre")
    code, out = delegate(world, capsys)
    refused(world, code, out)
    assert "factory next" in out


def test_critere_8_refus_ticket_qui_n_est_pas_l_etape_en_cours(
    make_project: ProjectFactory,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = make_project(T("01"), T("02", blocked_by="01"))
    (project / ".gitignore").write_text(".factory/\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "gitignore")
    fake_bin = tmp_path / "fakebin"
    fake_bin.mkdir()
    real_git = shutil.which("git")
    assert real_git is not None
    (fake_bin / "git").symlink_to(real_git)
    monkeypatch.setenv("PATH", str(fake_bin))
    env = Env(project, fake_bin, Path())
    ready(env, capsys, stream=codex_stream("R"), last_message="R")
    code, out = delegate(env, capsys, ticket="02")
    refused(env, code, out)


def test_critere_8_refus_role_claude_code_sans_tool(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    put_fake(world, "codex", stream=codex_stream("R"), last_message="R")
    take_next(world, capsys)  # le rôle développeur reste tenu par claude-code
    code, out = delegate(world, capsys)
    refused(world, code, out)
    assert "Agent" in out


def test_critere_8_refus_cli_absente(world: Env, capsys: pytest.CaptureFixture[str]) -> None:
    assign(world)  # aucun faux codex dans le PATH
    take_next(world, capsys)
    code, out = delegate(world, capsys)
    refused(world, code, out)
    assert "codex" in out


# --- Revue de sécurité 06-1 : environnement, --model, liens -----------------------------


def test_critere_7_et_8_env_du_faux_executable_sans_identifiants_git_ni_cles_des_autres_outils(
    world: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """C7/C8 : `LocalLauncher` retire les identifiants Git et les clés des autres outils."""
    ready(world, capsys, stream=codex_stream("R"), last_message="R")
    # FACTORY_DELEGATE_SOCKET choisit le SocketLauncher : il ne se pose pas ici.
    dropped = ("SSH_AUTH_SOCK", "GH_TOKEN", "GITHUB_TOKEN")
    for name in (*dropped, "ANTHROPIC_API_KEY"):
        monkeypatch.setenv(name, "secret")
    monkeypatch.setenv("OPENAI_API_KEY", "propre-a-codex")
    code, out = delegate(world, capsys)
    assert code == 0, out
    seen = calls(world)[0]["env"]
    for name in (*dropped, "ANTHROPIC_API_KEY"):
        assert name not in seen
    assert seen["OPENAI_API_KEY"] == "propre-a-codex"


def test_critere_8_refus_model_avec_tiret_initial_cli_jamais_lancee(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    ready(world, capsys, "agy", stream=agy_stream("R"))
    code, out = delegate(world, capsys, "--tool", "agy", "--model=-x")
    refused(world, code, out)


@pytest.mark.parametrize("link", ["delegate", "delegate/tmp"])
def test_critere_8_refus_lien_symbolique_sur_le_dossier_de_delegation(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path, link: str
) -> None:
    ready(world, capsys, stream=codex_stream("R"), last_message="R")
    target = tmp_path / "cible"
    target.mkdir()
    victim = target / "demo-01-1.log"
    victim.write_text("intact")
    base = world.project / ".factory"
    base.mkdir(exist_ok=True)
    if link == "delegate/tmp":
        (base / "delegate").mkdir(exist_ok=True)
    (base / link).symlink_to(target)
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert out.strip()
    assert calls(world) == []
    assert victim.read_text() == "intact"
    assert sorted(p.name for p in target.iterdir()) == ["demo-01-1.log"]


@pytest.mark.parametrize(
    ("tool", "flag", "value"), [("codex", "-s", "read-only"), ("agy", "--mode", "plan")]
)
def test_critere_4_delegate_final_en_acceptation_lance_le_testeur_en_lecture_seule(
    world: Env, capsys: pytest.CaptureFixture[str], tool: str, flag: str, value: str
) -> None:
    """Critère 4 (revue 09-1) : `delegate <feature> final`, phase `acceptance`."""
    env = world
    (env.project / "docs/features/demo/tickets/01-ticket.md").write_text(
        "# 01: Ticket 01\n\nStatus: done\nBlocked by: None\nSpec stories: 1\n"
        "Security boundary: no\n\n## What to build\nQuelque chose.\n"
    )
    state = {"feature": "demo", "feature_phase": "acceptance", "final_cycles": 1}
    state["tickets"] = {"01": {"phase": "done"}}
    (env.project / "docs/features/demo/state.json").write_text(json.dumps(state))
    git(env.project, "add", "-A")
    git(env.project, "commit", "-q", "-m", "acceptation")
    assign(env, tool, "gpt-6-sol", role="acceptance-tester")
    stream = codex_stream("RAPPORT") if tool == "codex" else agy_stream("RAPPORT")
    put_fake(env, tool, stream=stream, last_message="RAPPORT")
    assert run(["next", "demo", "--project", str(env.project)]) == 0
    code, out = delegate(env, capsys, ticket="final")
    assert code == 0, out
    argv = calls(env)[-1]["argv"]
    assert [flag, value] in [argv[i : i + 2] for i in range(len(argv) - 1)]


# --- Ticket 20 : rapport Codex lu dans le flux, sans fichier -o ----------------------


def test_critere_1_ticket_20_delegate_ne_passe_pas_le_fichier_o_a_codex(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    ready(world, capsys, stream=codex_stream("R"))
    code, out = delegate(world, capsys)
    assert code == 0, out
    assert "-o" not in calls(world)[0]["argv"]


def test_critere_2_ticket_20_rapport_pris_dans_le_flux_pas_dans_le_fichier(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    ready(world, capsys, stream=codex_stream("TEXTE-DU-FLUX"), last_message="TEXTE-DU-FICHIER")
    code, out = delegate(world, capsys)
    assert code == 0, out
    text = report_path(world, out).read_text(encoding="utf-8")
    assert "TEXTE-DU-FLUX" in text
    assert "TEXTE-DU-FICHIER" not in text


def test_critere_2_ticket_20_sans_agent_message_le_passage_est_en_erreur(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    lines_ = [line for line in codex_stream("R").splitlines() if '"agent_message"' not in line]
    ready(world, capsys, stream="\n".join(lines_) + "\n", last_message="TEXTE-DU-FICHIER")
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert "TEXTE-DU-FICHIER" not in out
    assert reports(world) == []


def test_critere_3_ticket_20_lien_plante_a_l_ancien_chemin_ne_fuit_pas_le_secret(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_bytes(b"SECRET-DE-L-UTILISATEUR\n")
    ready(world, capsys, stream=codex_stream("VRAI-RAPPORT"), plant_link=str(secret))
    code, out = delegate(world, capsys)
    assert code == 0, out
    text = report_path(world, out).read_text(encoding="utf-8")
    assert "VRAI-RAPPORT" in text
    assert "SECRET-DE-L-UTILISATEUR" not in text
    assert secret.read_bytes() == b"SECRET-DE-L-UTILISATEUR\n"


def test_critere_4_ticket_20_launcher_ne_lit_aucun_fichier_de_tmp_hors_safe_io(
    world: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    ready(world, capsys, stream=codex_stream("R"), last_message="R")
    seen: list[str] = []
    real_read = Path.read_text

    def spy(self: Path, *args: Any, **kwargs: Any) -> str:
        seen.append(str(self))
        return real_read(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", spy)
    code, out = delegate(world, capsys)
    assert code == 0, out
    assert [p for p in seen if "/delegate/tmp/" in p] == []


def test_critere_5_ticket_20_rapport_ecrit_par_remplacement_atomique(
    world: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    ready(world, capsys, stream=codex_stream("R"))
    replaced: list[str] = []
    real_replace = os.replace

    def spy(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
        replaced.append(str(dst))
        real_replace(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "replace", spy)
    code, out = delegate(world, capsys)
    assert code == 0, out
    assert any(p.endswith("demo-01-1.md") and "/delegate/tmp/" not in p for p in replaced), replaced


def test_critere_6_ticket_20_reset_at_de_la_sonde_agy_qui_n_est_pas_une_date_est_ignore(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    stream = (FIXTURES / "agy" / "quota.jsonl").read_text()
    usage = (FIXTURES / "agy" / "usage.json").read_text().strip()
    usage = usage.replace("0.9985393285751343", "0")  # créneau 5 h épuisé
    usage = usage.replace("2026-12-08T04:32:12Z", "\\u001b]0;PIRATE\\u0007zzz")
    ready(world, capsys, "agy", stream=stream, exit=1, usage=usage)
    code, out = delegate(world, capsys)
    assert code == 75, out
    assert "PIRATE" not in out
    assert "\x1b" not in out


def test_critere_7_ticket_20_lien_a_la_place_du_dossier_scratch_est_refuse(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    ready(world, capsys, stream=codex_stream("R"))
    target = tmp_path / "cible"
    target.mkdir()
    tmp = world.project / ".factory" / "delegate" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "demo-01-1-scratch").symlink_to(target)
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert "scratch" in out
    assert calls(world) == []
    assert list(target.iterdir()) == []
