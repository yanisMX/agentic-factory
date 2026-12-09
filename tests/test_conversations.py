"""Ticket 07 (roles-multi-outils) : conversations des passages délégués.

Seams : la CLI (`factory next` puis `factory delegate`) avec de faux exécutables, sur un
ticket en phase `code` dont le dernier commit d'usine est choisi ; `conversations.should_resume`
en table de cas ; `conversations.load` et `conversations.save`.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git
from test_delegate import (
    UUID,
    Env,
    agy_stream,
    assign,
    calls,
    codex_stream,
    delegate,
    journal_lines,
    put_fake,
    take_next,
    to_code_phase,
)

from factory import conversations
from factory.conversations import Conversation

OTHER = "7c1d9e52-3b4a-4f60-8a1e-2d5f6a7b8c90"
FORGED = "--dangerously-bypass-approvals-and-sandbox"
AGY_ID = "44d418a2-042f-4c48-b2da-c961d94d56df"
IDS = {"codex": UUID, "agy": AGY_ID}


@pytest.fixture
def world(make_project: ProjectFactory, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Env:
    """Projet avec un ticket prêt, `.factory/` ignoré, PATH réduit au seul git."""
    project = make_project(T("01"))
    (project / ".gitignore").write_text(".factory/\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "gitignore")
    fake_bin = tmp_path / "fakebin"
    fake_bin.mkdir()
    real_git = shutil.which("git")
    assert real_git is not None
    (fake_bin / "git").symlink_to(real_git)
    monkeypatch.setenv("PATH", str(fake_bin))
    config = Path(os.environ["XDG_CONFIG_HOME"]) / "agentic-factory" / "config.toml"
    return Env(project, fake_bin, config)


def factory_commit(env: Env, phase: str) -> None:
    """Commit vide au format d'`advance` (le seul qui fait foi pour `gitops.factory_commits`)."""
    body = (
        f"factory(01): {phase} — Ticket 01\n\nFactory-Agent: factory-developer\n"
        f"Factory-Ticket: 01\nFactory-Feature: demo\nFactory-Phase: {phase}\n"
    )
    git(env.project, "commit", "-q", "--allow-empty", "-m", body)


def stream_for(tool: str, thread: str) -> str:
    base = codex_stream("RAPPORT") if tool == "codex" else agy_stream("RAPPORT")
    return base.replace(IDS[tool], thread)


def stored_file(env: Env) -> Path:
    return env.project / ".factory" / "delegate" / "conversations.json"


def stored(env: Env) -> Conversation | None:
    return conversations.load(env.project, "demo", "01", "developer")


def code_pass(
    env: Env,
    capsys: pytest.CaptureFixture[str],
    last_phase: str,
    tool: str = "codex",
    *extra: str,
    thread: str = OTHER,
) -> tuple[int, str]:
    """Phase `code`, dernier commit d'usine `last_phase`, puis un passage délégué."""
    to_code_phase(env)
    factory_commit(env, last_phase)
    put_fake(env, tool, stream=stream_for(tool, thread), last_message="RAPPORT")
    take_next(env, capsys)
    calls_before = len(calls(env))
    code, out = delegate(env, capsys, *extra)
    assert len(calls(env)) == calls_before + (1 if code == 0 else 0), out
    return code, out


def last_argv(env: Env) -> list[str]:
    return [str(a) for a in calls(env)[-1]["argv"]]


def resumed_with(argv: list[str], tool: str, conversation_id: str) -> bool:
    if tool == "codex":
        return argv[:2] == ["exec", "resume"] and argv[2] == conversation_id
    return "--conversation" in argv and argv[argv.index("--conversation") + 1] == conversation_id


# --- Critère 1 : reprise ------------------------------------------------------------


@pytest.mark.parametrize("tool", ["codex", "agy"])
@pytest.mark.parametrize("last_phase", ["red", "tests-fix-1", "attempt-2"])
def test_critere_1_reprise_apres_red_tests_fix_ou_attempt_avec_la_conversation_enregistree(
    world: Env, capsys: pytest.CaptureFixture[str], tool: str, last_phase: str
) -> None:
    assign(world, tool, "m-x")
    conversations.save(
        world.project, "demo", "01", "developer", Conversation(tool, IDS[tool], "ready")
    )
    code, out = code_pass(world, capsys, last_phase, tool)
    assert code == 0, out
    assert resumed_with(last_argv(world), tool, IDS[tool])


def test_critere_1_de_bout_en_bout_l_etape_tests_enregistre_la_conversation_reprise_ensuite(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    assign(world, "codex", "gpt-6-sol")
    put_fake(world, "codex", stream=stream_for("codex", UUID), last_message="RAPPORT")
    take_next(world, capsys)
    code, out = delegate(world, capsys)  # étape tests : conversation neuve
    assert code == 0, out
    assert "resume" not in last_argv(world)
    saved = stored(world)
    assert saved is not None and (saved.tool, saved.conversation_id) == ("codex", UUID)
    assert saved.phase == "ready"
    code, out = code_pass(world, capsys, "red", "codex", thread=UUID)
    assert code == 0, out
    assert resumed_with(last_argv(world), "codex", UUID)
    again = stored(world)
    assert again is not None and again.conversation_id == UUID and again.phase == "code"


def test_critere_1_une_reprise_sans_conversation_enregistree_est_neuve(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    assign(world, "codex", "gpt-6-sol")
    code, out = code_pass(world, capsys, "red")
    assert code == 0, out
    assert "resume" not in last_argv(world)
    saved = stored(world)
    assert saved is not None and saved.conversation_id == OTHER


def test_critere_1_la_conversation_enregistree_ne_sert_qu_au_meme_ticket_et_au_meme_role(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    assign(world, "codex", "gpt-6-sol")
    conversations.save(
        world.project, "demo", "02", "developer", Conversation("codex", UUID, "ready")
    )
    conversations.save(
        world.project, "demo", "01", "reviewer", Conversation("codex", UUID, "ready")
    )
    code, out = code_pass(world, capsys, "red")
    assert code == 0, out
    assert "resume" not in last_argv(world) and UUID not in " ".join(last_argv(world))


# --- Critère 2 : conversation neuve après une review bloquante -----------------------


@pytest.mark.parametrize("tool", ["codex", "agy"])
@pytest.mark.parametrize("last_phase", ["review-1", "security-1", "review-2", "security-3"])
def test_critere_2_apres_une_review_bloquante_conversation_neuve_qui_remplace_l_entree(
    world: Env, capsys: pytest.CaptureFixture[str], tool: str, last_phase: str
) -> None:
    assign(world, tool, "m-x")
    conversations.save(
        world.project, "demo", "01", "developer", Conversation(tool, IDS[tool], "code")
    )
    code, out = code_pass(world, capsys, last_phase, tool, thread=OTHER)
    assert code == 0, out
    argv = last_argv(world)
    assert "resume" not in argv and "--conversation" not in argv
    assert IDS[tool] not in " ".join(argv)
    saved = stored(world)
    assert saved is not None and (saved.tool, saved.conversation_id) == (tool, OTHER)


def test_critere_2_une_review_entre_deux_passages_coupe_la_reprise_meme_apres_un_red_ancien(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    assign(world, "codex", "gpt-6-sol")
    conversations.save(
        world.project, "demo", "01", "developer", Conversation("codex", UUID, "code")
    )
    to_code_phase(world)
    factory_commit(world, "red")
    factory_commit(world, "review-1")  # le dernier commit d'usine fait foi, pas un red plus ancien
    put_fake(world, "codex", stream=stream_for("codex", OTHER), last_message="RAPPORT")
    take_next(world, capsys)
    code, out = delegate(world, capsys)
    assert code == 0, out
    assert "resume" not in last_argv(world)


# --- Critère 3 : conversation d'un autre outil ---------------------------------------


def test_critere_3_conversation_d_un_autre_outil_donne_une_conversation_neuve(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    assign(world, "codex", "gpt-6-sol")
    conversations.save(
        world.project, "demo", "01", "developer", Conversation("codex", UUID, "ready")
    )
    code, out = code_pass(world, capsys, "red", "agy", "--tool", "agy", thread=AGY_ID)
    assert code == 0, out
    argv = last_argv(world)
    assert calls(world)[-1]["tool"] == "agy"
    assert "--conversation" not in argv and UUID not in " ".join(argv)
    saved = stored(world)
    assert saved is not None and (saved.tool, saved.conversation_id) == ("agy", AGY_ID)


# --- Critère 4 : identifiant invalide ------------------------------------------------


def write_stored(env: Env, entry: object) -> None:
    path = stored_file(env)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"demo/01/developer": entry}))


@pytest.mark.parametrize("tool", ["codex", "agy"])
@pytest.mark.parametrize(
    "forged", [FORGED, "--model=x", "-1", "pas-un-uuid", UUID + "\n--yolo", ""]
)
def test_critere_4_identifiant_invalide_conversation_neuve_sans_l_identifiant_dans_argv(
    world: Env, capsys: pytest.CaptureFixture[str], tool: str, forged: str
) -> None:
    assign(world, tool, "m-x")
    write_stored(world, {"tool": tool, "conversation_id": forged, "phase": "ready"})
    before = journal_lines(world)
    code, out = code_pass(world, capsys, "red", tool, thread=OTHER)
    assert code == 0, out  # un identifiant forgé ne fait pas échouer le passage
    argv = last_argv(world)
    assert "resume" not in argv and "--conversation" not in argv
    assert (not forged or forged not in argv) and "--yolo" not in argv
    noted = [
        line
        for line in journal_lines(world)[len(before) :]
        if "conversation" in line and "invalide" in line
    ]
    assert len(noted) == 1, journal_lines(world)
    saved = stored(world)
    assert saved is not None and saved.conversation_id == OTHER  # l'entrée forgée est remplacée


@pytest.mark.parametrize(
    "entry",
    [
        {"tool": "codex", "conversation_id": 12, "phase": "ready"},
        {"tool": "codex", "conversation_id": ["a"], "phase": "ready"},
        {"tool": "codex"},
        "pas-un-objet",
        None,
    ],
)
def test_critere_4_entree_mal_formee_donne_une_conversation_neuve_sans_echec(
    world: Env, capsys: pytest.CaptureFixture[str], entry: object
) -> None:
    assign(world, "codex", "gpt-6-sol")
    write_stored(world, entry)
    code, out = code_pass(world, capsys, "red")
    assert code == 0, out
    assert "resume" not in last_argv(world)


def test_critere_4_fichier_illisible_donne_une_conversation_neuve_sans_echec(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    assign(world, "codex", "gpt-6-sol")
    stored_file(world).parent.mkdir(parents=True, exist_ok=True)
    stored_file(world).write_text("{pas du json")
    code, out = code_pass(world, capsys, "red")
    assert code == 0, out
    assert "resume" not in last_argv(world)
    saved = stored(world)
    assert saved is not None and saved.conversation_id == OTHER


# --- should_resume : table de cas -----------------------------------------------------

CODEX = Conversation("codex", UUID, "ready")


@pytest.mark.parametrize(
    ("phase", "last", "conv", "tool", "expected"),
    [
        ("code", "red", CODEX, "codex", True),
        ("code", "tests-fix-1", CODEX, "codex", True),
        ("code", "tests-fix-12", CODEX, "codex", True),
        ("code", "attempt-1", CODEX, "codex", True),
        ("code", "attempt-3", CODEX, "codex", True),
        ("code", "review-1", CODEX, "codex", False),
        ("code", "security-2", CODEX, "codex", False),
        ("code", "green", CODEX, "codex", False),
        ("code", "blocked", CODEX, "codex", False),
        ("code", None, CODEX, "codex", False),
        ("ready", "red", CODEX, "codex", False),
        ("tests-fix", "red", CODEX, "codex", False),
        ("review", "red", CODEX, "codex", False),
        ("code", "red", None, "codex", False),
        ("code", "red", CODEX, "agy", False),
        ("code", "red", Conversation("codex", FORGED, "ready"), "codex", False),
        ("code", "red", Conversation("codex", "", "ready"), "codex", False),
        ("code", "red", Conversation("agy", "pas-un-uuid", "ready"), "agy", False),
        ("code", "red", Conversation("agy", AGY_ID, "ready"), "agy", True),
    ],
)
def test_critere_1_a_4_should_resume_table_de_cas(
    phase: str, last: str | None, conv: Conversation | None, tool: str, expected: bool
) -> None:
    assert conversations.should_resume(phase, last, conv, tool) is expected


# --- load et save ----------------------------------------------------------------------


def test_load_save_aller_retour_par_fonctionnalite_ticket_et_role(tmp_path: Path) -> None:
    assert conversations.load(tmp_path, "demo", "01", "developer") is None
    first, second = Conversation("codex", UUID, "ready"), Conversation("agy", AGY_ID, "code")
    conversations.save(tmp_path, "demo", "01", "developer", first)
    conversations.save(tmp_path, "demo", "02", "developer", second)
    assert conversations.load(tmp_path, "demo", "01", "developer") == first
    assert conversations.load(tmp_path, "demo", "02", "developer") == second
    assert conversations.load(tmp_path, "demo", "01", "reviewer") is None
    assert conversations.load(tmp_path, "autre", "01", "developer") is None
    conversations.save(tmp_path, "demo", "01", "developer", second)  # remplace, ne s'ajoute pas
    assert conversations.load(tmp_path, "demo", "01", "developer") == second
    data = json.loads((tmp_path / ".factory" / "delegate" / "conversations.json").read_text())
    assert set(data) == {"demo/01/developer", "demo/02/developer"}


# --- Notes : jetons cumulés d'une reprise Codex (revue 06-1) ---------------------------


def test_revue_06_1_le_total_cumule_de_jetons_est_enregistre_avec_la_conversation(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Le total du fil (46 285 dans resume.jsonl) est gardé : le passage suivant le soustrait."""
    assign(world, "codex", "gpt-6-sol")
    entry = {"tool": "codex", "conversation_id": UUID, "phase": "ready", "tokens": 23097}
    write_stored(world, entry)
    to_code_phase(world)
    factory_commit(world, "red")
    resume = (Path(__file__).parent / "fixtures/tools/codex/resume.jsonl").read_text()
    put_fake(world, "codex", stream=resume, last_message="RAPPORT")
    take_next(world, capsys)
    code, out = delegate(world, capsys)
    assert code == 0, out
    assert resumed_with(last_argv(world), "codex", UUID)
    saved = stored(world)
    assert saved is not None and getattr(saved, "tokens", None) == 46285


# --- Revue 07-1 : lien symbolique, entrée périmée, relais Claude Code --------------------

WITNESS_TEXT = "TEMOIN-INTACT\n"


def link_during_pass(env: Env, target: Path) -> None:
    """Le faux exécutable remplace conversations.json par un lien vers `target`."""
    script = env.bin / "codex"
    code = (
        "cwd = Path.cwd()\n"
        "_p = cwd / '.factory' / 'delegate' / 'conversations.json'\n"
        "_p.parent.mkdir(parents=True, exist_ok=True)\n"
        "_p.unlink(missing_ok=True)\n"
        f"_p.symlink_to({str(target)!r})\n"
    )
    script.write_text(script.read_text().replace("cwd = Path.cwd()\n", code, 1))


def test_revue_07_1_un_lien_pose_pendant_le_passage_n_ecrase_pas_sa_cible(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    witness = tmp_path / "temoin.txt"
    witness.write_text(WITNESS_TEXT)
    assign(world, "codex", "gpt-6-sol")
    to_code_phase(world)
    put_fake(world, "codex", stream=stream_for("codex", UUID), last_message="RAPPORT")
    link_during_pass(world, witness)
    take_next(world, capsys)
    code, out = delegate(world, capsys)
    assert code == 0, out
    assert witness.read_text() == WITNESS_TEXT
    saved = stored(world)
    assert saved is not None and saved.conversation_id == UUID


def test_revue_07_1_un_lien_existant_se_lit_comme_pas_de_conversation_et_reste_intact(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    witness = tmp_path / "temoin.json"
    entry = {"tool": "codex", "conversation_id": UUID, "phase": "ready"}
    witness.write_text(json.dumps({"demo/01/developer": entry}))
    before = witness.read_text()
    stored_file(world).parent.mkdir(parents=True, exist_ok=True)
    stored_file(world).symlink_to(witness)
    assert stored(world) is None
    assign(world, "codex", "gpt-6-sol")
    code, out = code_pass(world, capsys, "red")
    assert code == 0, out
    assert "resume" not in last_argv(world)
    assert witness.read_text() == before


def test_revue_07_1_critere_2_un_passage_neuf_sans_identifiant_retire_l_entree(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    assign(world, "codex", "gpt-6-sol")
    conversations.save(
        world.project, "demo", "01", "developer", Conversation("codex", UUID, "code")
    )
    conversations.save(
        world.project, "demo", "01", "reviewer", Conversation("codex", OTHER, "review")
    )
    to_code_phase(world)
    factory_commit(world, "review-1")
    no_id = "".join(
        line for line in stream_for("codex", OTHER).splitlines(True) if "thread.started" not in line
    )
    put_fake(world, "codex", stream=no_id, last_message="RAPPORT")
    take_next(world, capsys)
    code, out = delegate(world, capsys)
    assert code == 0, out
    assert "resume" not in last_argv(world)
    assert stored(world) is None
    assert conversations.load(world.project, "demo", "01", "reviewer") is not None


def test_revue_07_1_relais_claude_code_reprend_avec_resume_et_non_session_id(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    from test_delegate import claude_stream

    conversations.save(
        world.project, "demo", "01", "developer", Conversation("claude-code", UUID, "ready")
    )
    to_code_phase(world)
    factory_commit(world, "red")
    put_fake(world, "claude", stream=claude_stream("RAPPORT"))
    take_next(world, capsys)
    code, out = delegate(world, capsys, "--tool", "claude-code")
    assert code == 0, out
    argv = last_argv(world)
    assert "--resume" in argv and argv[argv.index("--resume") + 1] == UUID
    assert "--session-id" not in argv


# --- Revue 07-2 : fichier temporaire prévisible -------------------------------------------


def link_temporaries_during_pass(env: Env, target: Path) -> None:
    """Le faux exécutable pose des liens vers `target` sur les noms prévisibles du dossier."""
    script = env.bin / "codex"
    code = (
        "cwd = Path.cwd()\n"
        "_os = __import__('os')\n"
        "_d = cwd / '.factory' / 'delegate'\n"
        "_d.mkdir(parents=True, exist_ok=True)\n"
        "for _n in (f'conversations.json.{_os.getppid()}.tmp', 'conversations.json.tmp',\n"
        "           'conversations.tmp', f'conversations.{_os.getppid()}.tmp'):\n"
        "    (_d / _n).unlink(missing_ok=True)\n"
        f"    (_d / _n).symlink_to({str(target)!r})\n"
    )
    script.write_text(script.read_text().replace("cwd = Path.cwd()\n", code, 1))


def test_revue_07_2_un_lien_sur_le_fichier_temporaire_n_ecrase_pas_sa_cible(
    world: Env, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    witness = tmp_path / "temoin-tmp.txt"
    witness.write_text(WITNESS_TEXT)
    assign(world, "codex", "gpt-6-sol")
    to_code_phase(world)
    put_fake(world, "codex", stream=stream_for("codex", UUID), last_message="RAPPORT")
    link_temporaries_during_pass(world, witness)
    take_next(world, capsys)
    code, out = delegate(world, capsys)
    assert code == 0, out
    assert witness.read_text() == WITNESS_TEXT
    saved = stored(world)
    assert saved is not None and saved.conversation_id == UUID


# --- Revue de sécurité 07-1 : FIFO et fichier trop gros ------------------------------------

import subprocess  # noqa: E402
import sys  # noqa: E402

import factory as _factory_pkg  # noqa: E402

_REPO_ROOT = str(Path(_factory_pkg.__file__).resolve().parent.parent)
_LIMIT_S = 20


def _child_env() -> dict[str, str]:
    return {**os.environ, "PYTHONPATH": _REPO_ROOT}


def _fifo_during_pass(env: Env) -> None:
    """Le faux exécutable remplace conversations.json par une FIFO sans lecteur."""
    script = env.bin / "codex"
    code = (
        "cwd = Path.cwd()\n"
        "_p = cwd / '.factory' / 'delegate' / 'conversations.json'\n"
        "_p.parent.mkdir(parents=True, exist_ok=True)\n"
        "_p.unlink(missing_ok=True)\n"
        "import os as _os\n"
        "_os.mkfifo(_p)\n"
    )
    script.write_text(script.read_text().replace("cwd = Path.cwd()\n", code, 1))


def _load_in_child(env: Env) -> subprocess.CompletedProcess[str]:
    prog = (
        "import sys\nfrom pathlib import Path\nfrom factory import conversations\n"
        "r = conversations.load(Path(sys.argv[1]), 'demo', '01', 'developer')\n"
        "print('NONE' if r is None else 'FOUND')\n"
    )
    return subprocess.run(
        [sys.executable, "-c", prog, str(env.project)],
        capture_output=True,
        text=True,
        timeout=_LIMIT_S,
        env=_child_env(),
    )


def test_revue_securite_07_1_une_fifo_posee_pendant_le_passage_ne_bloque_pas_delegate(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    assign(world, "codex", "gpt-6-sol")
    to_code_phase(world)
    put_fake(world, "codex", stream=stream_for("codex", UUID), last_message="RAPPORT")
    _fifo_during_pass(world)
    take_next(world, capsys)
    done = subprocess.run(
        [sys.executable, "-m", "factory", "delegate", "demo", "01"]
        + ["--project", str(world.project)],
        capture_output=True,
        text=True,
        timeout=_LIMIT_S,
        env=_child_env(),
    )
    assert done.returncode == 0, done.stdout + done.stderr
    saved = stored(world)
    assert saved is not None and saved.conversation_id == UUID


def test_revue_securite_07_1_une_fifo_posee_avant_le_passage_se_lit_comme_vide(
    world: Env,
) -> None:
    stored_file(world).parent.mkdir(parents=True, exist_ok=True)
    os.mkfifo(stored_file(world))
    done = _load_in_child(world)
    assert done.stdout.strip() == "NONE", done.stdout + done.stderr


def test_revue_securite_07_1_un_fichier_plus_gros_que_un_mio_se_lit_comme_vide(
    world: Env,
) -> None:
    entry = {"tool": "codex", "conversation_id": UUID, "phase": "ready", "pad": "x" * (1 << 20)}
    stored_file(world).parent.mkdir(parents=True, exist_ok=True)
    stored_file(world).write_text(json.dumps({"demo/01/developer": entry}))
    assert stored_file(world).stat().st_size > 1 << 20
    assert stored(world) is None
