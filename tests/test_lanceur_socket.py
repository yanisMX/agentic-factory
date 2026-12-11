"""Ticket 10 (roles-multi-outils) : `launch.SocketLauncher`, client du courtier de Studio.

Seam : un faux courtier (serveur de socket Unix dans le test) qui enregistre la demande et rend
une réponse choisie ; la CLI `factory delegate` avec `FACTORY_DELEGATE_SOCKET`, et un faux
exécutable `codex` qui note ses appels (preuve qu'aucun lancement local n'a lieu).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from test_delegate import (  # noqa: F401
    Env,
    assign,
    calls,
    codex_stream,
    delegate,
    journal_lines,
    put_fake,
    ready,
    reports,
    run,
    take_next,
)
from test_delegate import world as delegate_world  # noqa: F401

from factory import delegate as delegate_mod
from factory import launch
from factory.roles import RoleSetting
from factory.runner import run_bounded
from factory.tools import PassSpec

MIB = 1024 * 1024
KEYS = {"v", "project", "feature", "ticket", "tool", "model", "spec_sha256"}


def reply(**changes: object) -> bytes:
    outcome: dict[str, object] = {
        "status": "ok",
        "report": "RAPPORT DU COURTIER",
        "conversation_id": None,
        "tokens": 42,
        "reset_at": None,
        "detail": "",
    }
    body: dict[str, object] = {"v": 1, "outcome": outcome, "timed_out": False, "duration_ms": 123}
    for key, value in changes.items():
        if key.startswith("outcome_"):
            outcome[key.removeprefix("outcome_")] = value
        else:
            body[key] = value
    return json.dumps(body).encode() + b"\n"


class Broker:
    """Faux courtier : une connexion à la fois, une ligne lue, une réponse rendue."""

    def __init__(self, path: Path, answer: bytes | None, on_request: Callable[[], None] | None):
        self.path = path
        self.answer = answer  # None : ferme sans répondre
        self.on_request = on_request
        self.requests: list[bytes] = []
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(str(path))
        self.server.listen(4)
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self) -> None:
        while True:
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            with conn:
                data = b""
                while not data.endswith(b"\n"):
                    chunk = conn.recv(65536)
                    if not chunk:
                        break
                    data += chunk
                self.requests.append(data)
                if self.on_request:
                    self.on_request()
                if self.answer is not None:
                    conn.sendall(self.answer)

    def close(self) -> None:
        self.server.close()


@pytest.fixture
def world(delegate_world: Env) -> Env:  # noqa: F811
    return delegate_world


@pytest.fixture
def sock_dir() -> Iterator[Path]:
    path = Path(tempfile.mkdtemp(prefix="fb", dir="/tmp"))  # chemin court : limite AF_UNIX
    yield path
    shutil.rmtree(path, ignore_errors=True)


@pytest.fixture
def broker(sock_dir: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., Broker]]:
    made: list[Broker] = []

    def start(answer: bytes | None, on_request: Callable[[], None] | None = None) -> Broker:
        item = Broker(sock_dir / "b.sock", answer, on_request)
        monkeypatch.setenv("FACTORY_DELEGATE_SOCKET", str(item.path))
        made.append(item)
        return item

    yield start
    for item in made:
        item.close()


def spec_for(project: Path) -> PassSpec:
    return PassSpec(
        project=str(project),
        feature="demo",
        ticket="01",
        role="developer",
        setting=RoleSetting("codex", "gpt-6-sol", "high", 60, "usine"),
        read_only=False,
        prompt="PROMPT-SECRET-DE-L-ORCHESTRATEUR",
        resume_id=None,
        session_id=None,
        scratch_dir=str(project / ".factory" / "delegate" / "tmp"),
        last_message_path=str(project / ".factory" / "delegate" / "tmp" / "last.md"),
        hook_command="HOOK-SECRET",
    )


def no_local_launch(env: Env) -> None:
    assert calls(env) == [], "la CLI locale a été lancée"


# --- Critère 1 : la demande ------------------------------------------------------------


def test_critere_1_la_demande_est_une_ligne_json_sans_argv_prompt_ni_sandbox(
    tmp_path: Path, broker: Callable[..., Broker]
) -> None:
    item = broker(reply())
    result = launch.SocketLauncher(str(item.path)).launch(spec_for(tmp_path))
    assert result.outcome.report == "RAPPORT DU COURTIER"
    raw = item.requests[0]
    assert raw.endswith(b"\n") and raw.count(b"\n") == 1
    request = json.loads(raw)
    assert set(request) == KEYS
    assert request["v"] == 1
    assert request["project"] == str(tmp_path)
    assert (request["feature"], request["ticket"]) == ("demo", "01")
    assert (request["tool"], request["model"]) == ("codex", "gpt-6-sol")
    assert re.fullmatch(r"[0-9a-f]{64}", request["spec_sha256"])
    for secret in (b"PROMPT-SECRET", b"HOOK-SECRET", b"argv", b"sandbox", b"prompt"):
        assert secret not in raw


def test_critere_1_modele_absent_est_null_et_l_empreinte_suit_la_demande(
    tmp_path: Path, broker: Callable[..., Broker]
) -> None:
    item = broker(reply())
    base = spec_for(tmp_path)
    launcher = launch.SocketLauncher(str(item.path))
    launcher.launch(base)
    other = PassSpec(**{**base.__dict__, "prompt": "AUTRE PROMPT"})
    launcher.launch(other)
    first, second = (json.loads(r) for r in item.requests)
    assert first["spec_sha256"] != second["spec_sha256"]
    bare = PassSpec(**{**base.__dict__, "setting": RoleSetting("agy", None, None, 60, "défaut")})
    launcher.launch(bare)
    third = json.loads(item.requests[2])
    assert third["model"] is None and third["tool"] == "agy"


def test_critere_1_par_la_cli_la_demande_ne_porte_pas_le_prompt_du_role(
    world: Env, capsys: pytest.CaptureFixture[str], broker: Callable[..., Broker]
) -> None:
    ready(world, capsys, stream=codex_stream("R"), last_message="R")
    item = broker(reply())
    code, out = delegate(world, capsys)
    assert code == 0, out
    request = json.loads(item.requests[0])
    assert set(request) == KEYS
    assert request["tool"] == "codex" and request["model"] == "gpt-6-sol"
    assert request["project"] == str(world.project.resolve())
    assert "factory-developer" not in item.requests[0].decode()
    no_local_launch(world)


# --- Critère 2 : réponse valide, même `finish` que le lancement local --------------------


def test_critere_2_reponse_valide_rapport_journal_et_code_0(
    world: Env, capsys: pytest.CaptureFixture[str], broker: Callable[..., Broker]
) -> None:
    ready(world, capsys)
    broker(reply(outcome_report="ligne\x1b[31m rouge\x07 fin"))
    code, out = delegate(world, capsys)
    assert code == 0, out
    (report,) = reports(world)
    assert report.read_text() == "ligne rouge fin"  # séquence ANSI et contrôle retirés par finish
    assert str(report) in out
    assert len([line for line in journal_lines(world) if "| delegate :" in line]) == 2
    assert "RAPPORT DU COURTIER" not in "\n".join(journal_lines(world))
    pending = world.project / ".factory" / "delegate" / "pending" / "demo-01.json"
    data = json.loads(pending.read_text())
    assert data["status"] == "ok" and data["tokens"] == 42 and data["duration_ms"] == 123
    no_local_launch(world)


def test_critere_2_quota_du_courtier_donne_75_sans_rapport(
    world: Env, capsys: pytest.CaptureFixture[str], broker: Callable[..., Broker]
) -> None:
    ready(world, capsys)
    broker(
        reply(
            outcome_status="quota",
            outcome_report=None,
            outcome_reset_at="2026-12-10T08:00:00Z",
        )
    )
    code, out = delegate(world, capsys)
    assert code == 75, out
    assert "2026-12-10T08:00:00Z" in out
    assert reports(world) == []
    no_local_launch(world)


def test_critere_2_duree_depassee_signalee_par_le_courtier_donne_1(
    world: Env, capsys: pytest.CaptureFixture[str], broker: Callable[..., Broker]
) -> None:
    ready(world, capsys)
    broker(reply(timed_out=True, outcome_status="error", outcome_report=None))
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert reports(world) == []
    pending = world.project / ".factory" / "delegate" / "pending" / "demo-01.json"
    assert json.loads(pending.read_text())["status"] == "timeout"


def test_critere_2_erreur_du_courtier_donne_1_sans_rapport(
    world: Env, capsys: pytest.CaptureFixture[str], broker: Callable[..., Broker]
) -> None:
    ready(world, capsys)
    broker(reply(outcome_status="error", outcome_report=None, outcome_detail="CLI en échec"))
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert reports(world) == []


# --- Critère 3 : réponse mal formée ------------------------------------------------------

MALFORMED = {
    "json_illisible": b"ceci n'est pas du json\n",
    "pas_un_objet": b"[1, 2]\n",
    "rapport_plus_de_1_mo": reply(outcome_report="x" * (MIB + 1)),
    "jetons_negatifs": reply(outcome_tokens=-1),
    "duree_negative": reply(duration_ms=-5),
    "heure_non_iso": reply(outcome_status="quota", outcome_report=None, outcome_reset_at="demain"),
    "version_inconnue": reply(v=2),
    "statut_inconnu": reply(outcome_status="peut-etre"),
    "rapport_non_texte": reply(outcome_report=123),
    "booleen_pour_entier": reply(duration_ms=True),
    "conversation_commence_par_un_tiret": reply(
        outcome_conversation_id="--dangerously-bypass-approvals-and-sandbox"
    ),
}


@pytest.mark.parametrize("name", sorted(MALFORMED))
def test_critere_3_reponse_mal_formee_donne_1_sans_rapport(
    world: Env, capsys: pytest.CaptureFixture[str], broker: Callable[..., Broker], name: str
) -> None:
    ready(world, capsys)
    broker(MALFORMED[name])
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert reports(world) == []
    no_local_launch(world)


def test_critere_3_rapport_de_1_mo_exactement_reste_accepte(
    world: Env, capsys: pytest.CaptureFixture[str], broker: Callable[..., Broker]
) -> None:
    """Témoin de la borne : 1 Mo passe, 1 Mo + 1 octet est refusé."""
    ready(world, capsys)
    broker(reply(outcome_report="x" * MIB))
    code, out = delegate(world, capsys)
    assert code == 0, out
    assert len(reports(world)) == 1


# --- Critère 4 : socket absent ou fermé, aucun repli local --------------------------------


def test_critere_4_socket_absent_donne_1_sans_lancement_local(
    world: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, sock_dir: Path
) -> None:
    ready(world, capsys, stream=codex_stream("R"), last_message="R")
    monkeypatch.setenv("FACTORY_DELEGATE_SOCKET", str(sock_dir / "absent.sock"))
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert reports(world) == []
    no_local_launch(world)


def test_critere_4_socket_ferme_sans_reponse_donne_1_sans_lancement_local(
    world: Env, capsys: pytest.CaptureFixture[str], broker: Callable[..., Broker]
) -> None:
    ready(world, capsys, stream=codex_stream("R"), last_message="R")
    item = broker(None)
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert len(item.requests) == 1
    assert reports(world) == []
    no_local_launch(world)


def test_critere_4_fichier_ordinaire_a_la_place_du_socket_donne_1(
    world: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch, sock_dir: Path
) -> None:
    ready(world, capsys, stream=codex_stream("R"), last_message="R")
    fake = sock_dir / "pas-un-socket"
    fake.write_text("")
    monkeypatch.setenv("FACTORY_DELEGATE_SOCKET", str(fake))
    code, out = delegate(world, capsys)
    assert code == 1, out
    no_local_launch(world)


def test_critere_4_launcher_leve_ou_rend_une_erreur_jamais_un_rapport(
    tmp_path: Path, sock_dir: Path
) -> None:
    """Au niveau du lanceur : socket absent, pas de rapport ni de lancement local."""
    launcher = launch.SocketLauncher(str(sock_dir / "absent.sock"))
    result = launcher.launch(spec_for(tmp_path))
    assert result.outcome.status == "error" and not result.outcome.report


# --- Revue 06-security-1 : FACTORY_DELEGATE_SOCKET n'atteint pas la CLI déléguée ----------


def test_critere_4_variable_du_socket_absente_de_l_environnement_de_la_cli_locale(
    world: Env,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    sock_dir: Path,
) -> None:
    """Revue 06-security-1 : `LocalLauncher` retire la variable (env_drop), vérifié par la CLI."""
    ready(world, capsys, stream=codex_stream("R"), last_message="R")
    monkeypatch.setenv("FACTORY_DELEGATE_SOCKET", str(sock_dir / "x.sock"))
    monkeypatch.setattr(launch, "from_env", lambda env: launch.LocalLauncher())
    code, out = delegate(world, capsys)
    assert code == 0, out
    assert "FACTORY_DELEGATE_SOCKET" not in calls(world)[0]["env"]


def test_critere_4_from_env_choisit_le_socket_seulement_si_la_variable_existe(
    sock_dir: Path,
) -> None:
    assert isinstance(
        launch.from_env({"FACTORY_DELEGATE_SOCKET": str(sock_dir / "s")}), launch.SocketLauncher
    )
    assert isinstance(launch.from_env({}), launch.LocalLauncher)


# --- Revue 06-2 : liens reposés pendant le passage, et journal brut --------------------------


def test_critere_2_lien_pose_sur_le_dossier_de_delegation_pendant_le_passage_refuse_le_rapport(
    world: Env,
    capsys: pytest.CaptureFixture[str],
    broker: Callable[..., Broker],
    tmp_path: Path,
) -> None:
    """Revue 06-2 : `finish` refait le contrôle des liens ; la cible reste vide."""
    ready(world, capsys)
    target = tmp_path / "cible"
    target.mkdir()
    base = world.project / ".factory"

    def swap() -> None:
        shutil.move(str(base / "delegate"), str(base / "delegate.bak"))
        (base / "delegate").symlink_to(target)

    broker(reply(), swap)
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert "lien symbolique" in out
    assert list(target.iterdir()) == []


def test_critere_6_run_bounded_remplace_un_lien_pose_a_la_place_du_journal(tmp_path: Path) -> None:
    """Revue 06-2 : la cible du lien reste intacte, le journal est un vrai fichier."""
    victim = tmp_path / "victime.txt"
    victim.write_text("intact")
    log = tmp_path / "run.log"
    log.symlink_to(victim)
    run_bounded(
        tmp_path,
        ["/bin/echo", "bonjour"],
        stdin=None,
        env=dict(os.environ),
        timeout_s=10,
        log_path=log,
    )
    assert victim.read_text() == "intact"
    assert not log.is_symlink() and log.is_file()
    assert "bonjour" in log.read_text()


# --- Revue 10-1 : empreinte déterministe, liens, délai, journal ------------------------------


def test_critere_1_deux_prepare_sur_le_meme_etat_donnent_le_meme_spec_sha256_codex(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Revue 10-1 : le courtier recalcule le passage, l'empreinte ne dépend d'aucun hasard."""
    ready(world, capsys)
    first = delegate_mod.prepare(world.project, "demo", "01")
    second = delegate_mod.prepare(world.project, "demo", "01")
    assert launch.spec_sha256(first.spec) == launch.spec_sha256(second.spec)


def test_critere_1_deux_prepare_sur_le_meme_etat_donnent_le_meme_spec_sha256_claude_code(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Revue 10-1 : `session_id` (UUID aléatoire de Claude Code) reste hors de l'empreinte."""
    ready(world, capsys)
    put_fake(world, "claude")
    first = delegate_mod.prepare(world.project, "demo", "01", "claude-code", None)
    second = delegate_mod.prepare(world.project, "demo", "01", "claude-code", None)
    assert first.spec.session_id and second.spec.session_id
    assert launch.spec_sha256(first.spec) == launch.spec_sha256(second.spec)


def test_critere_6_drain_sans_ouverture_du_journal_tue_le_groupe_et_leve_une_erreur(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Revue 10-1 (06-security-2) : `os.open` du journal échoue, le groupe est tué, erreur."""
    log = tmp_path / "run.log"
    pidfile = tmp_path / "pid"
    real_open = os.open

    def fail_on_log(path: object, *args: object, **kwargs: object) -> int:
        if Path(str(path)) == log:
            deadline = time.monotonic() + 5  # laisse le shell écrire son pid avant l'échec
            while time.monotonic() < deadline and not pidfile.read_text().strip():
                time.sleep(0.01)
            raise OSError("lien reposé")
        return real_open(path, *args, **kwargs)  # type: ignore[arg-type]

    pidfile.write_text("")
    monkeypatch.setattr("factory.runner.os.open", fail_on_log)
    started = time.monotonic()
    with pytest.raises(OSError):
        run_bounded(
            tmp_path,
            ["/bin/sh", "-c", f"echo $$ > {pidfile}; sleep 30"],
            stdin=None,
            env=dict(os.environ),
            timeout_s=20,
            log_path=log,
        )
    assert time.monotonic() - started < 10, "le groupe n'a pas été tué par `drain`"
    pid = int(pidfile.read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(pid, 0)


def test_critere_2_lien_pose_a_la_place_de_pending_pendant_le_passage_refuse_finish(
    world: Env,
    capsys: pytest.CaptureFixture[str],
    broker: Callable[..., Broker],
    tmp_path: Path,
) -> None:
    """Revue 10-1 : `finish` contrôle aussi `.factory/delegate/pending` ; la cible reste vide."""
    ready(world, capsys)
    target = tmp_path / "cible"
    target.mkdir()
    pending = world.project / ".factory" / "delegate" / "pending"

    def swap() -> None:
        shutil.rmtree(pending, ignore_errors=True)
        pending.symlink_to(target)

    broker(reply(), swap)
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert "lien symbolique" in out
    assert list(target.iterdir()) == []


def test_critere_4_courtier_qui_accepte_sans_jamais_repondre_donne_une_erreur_apres_le_delai(
    tmp_path: Path, broker: Callable[..., Broker], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Revue 10-1 : délai du socket = durée du passage + `launch.SOCKET_MARGIN_S` (marge)."""
    release = threading.Event()
    item = broker(None, lambda: release.wait(10))
    monkeypatch.setattr(launch, "timeout_seconds", lambda setting: 0.3)
    monkeypatch.setattr(launch, "SOCKET_MARGIN_S", 0.0, raising=False)
    results: list[launch.LaunchResult] = []
    thread = threading.Thread(
        target=lambda: results.append(
            launch.SocketLauncher(str(item.path)).launch(spec_for(tmp_path))
        ),
        daemon=True,
    )
    thread.start()
    thread.join(timeout=5)
    release.set()
    assert not thread.is_alive(), "le client attend sans fin un courtier muet"
    assert results[0].outcome.status == "error" and not results[0].outcome.report
