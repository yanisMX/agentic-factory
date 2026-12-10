"""Ticket 17 (roles-multi-outils) : écriture sûre de la table des rôles et reliquats de reviews.

Seams : la CLI (`factory.cli.main`) avec un `XDG_CONFIG_HOME` temporaire et de faux exécutables ;
`vault.set_config` ; `safe_io`, `roles_store.fingerprint`, `runner.run_bounded`, `launch`.
"""

from __future__ import annotations

import json
import os
import socket
import stat
import tempfile
import threading
import time
import tomllib
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import T, git, write_ticket
from test_advance_passage_delegue import (
    advance_cli,
    delegate_pass,
    implement,
    usine,
)
from test_advance_passage_delegue import world as t08_world  # noqa: F401
from test_delegate import Env, calls, codex_stream, delegate, ready, reports, run
from test_delegate import world as delegate_world  # noqa: F401
from test_lanceur_socket import Broker, broker, sock_dir, spec_for  # noqa: F401

from factory import gitops, launch, lock, roles_store, safe_io, snapshot, vault
from factory.runner import run_bounded

ARCHITECTURE = Path(__file__).parent.parent / "docs/features/roles-multi-outils/architecture.md"
ROOT_USER = hasattr(os, "geteuid") and os.geteuid() == 0


@pytest.fixture
def usine_toml() -> Path:
    return Path(os.environ["XDG_CONFIG_HOME"]) / "agentic-factory" / "config.toml"


@pytest.fixture
def site(tmp_path: Path) -> Path:
    project = tmp_path / "atelier"
    project.mkdir()
    return project


@pytest.fixture
def world(delegate_world: Env) -> Env:  # noqa: F811
    return delegate_world


@pytest.fixture
def world8(t08_world: Env) -> Env:  # noqa: F811
    return t08_world


def refused(capsys: pytest.CaptureFixture[str], argv: list[str]) -> str:
    """Lance la CLI, exige « Refusé : » et le code 1, rend la sortie d'erreur."""
    capsys.readouterr()
    assert run(argv) == 1
    err = capsys.readouterr().err
    assert "Refusé : " in err
    assert "Traceback" not in err
    return err


def tree(path: Path) -> dict[str, bytes | None]:
    return {
        str(p.relative_to(path)): p.read_bytes() if p.is_file() else None
        for p in sorted(path.rglob("*"))
    }


# --- critère 1 : `<projet>/.factory` est un lien symbolique -------------------------------

SET_OU_RESET = [["set", "developer", "codex"], ["reset", "developer"]]


@pytest.mark.parametrize("command", SET_OU_RESET)
def test_critere_1_dossier_factory_lien_vers_un_dossier_avec_table_cible_inchangee(
    site: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    (ailleurs / "config.toml").write_text('[roles.developer]\ntool = "agy"\ntimeout_minutes = 30\n')
    (site / ".factory").symlink_to(ailleurs)
    before = tree(ailleurs)
    refused(capsys, ["roles", *command, "--project", str(site)])
    assert tree(ailleurs) == before


@pytest.mark.parametrize("command", SET_OU_RESET)
def test_critere_1_dossier_factory_lien_vers_un_dossier_vide_ne_recoit_aucun_fichier(
    site: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    (site / ".factory").symlink_to(ailleurs)
    refused(capsys, ["roles", *command, "--project", str(site)])
    assert list(ailleurs.iterdir()) == []


def test_critere_1_la_regle_est_notee_sous_c13_dans_l_architecture() -> None:
    lignes = [x for x in ARCHITECTURE.read_text().splitlines() if x.startswith("| C13 |")]
    assert len(lignes) == 1
    assert "lien symbolique" in lignes[0] and ".factory" in lignes[0]


# --- critère 2 : un lien posé entre le contrôle et l'écriture n'est pas suivi -------------


@pytest.mark.parametrize("cote", ["usine", "projet"])
def test_critere_2_lien_pose_entre_le_controle_et_l_ecriture_laisse_la_cible_inchangee(
    site: Path,
    tmp_path: Path,
    usine_toml: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    cote: str,
) -> None:
    victime = tmp_path / "victime.toml"
    victime.write_text("VICTIME\n")
    if cote == "usine":
        usine_toml.parent.mkdir(parents=True)
        path, extra = usine_toml, []
    else:
        (site / ".factory").mkdir()
        path, extra = site / ".factory" / "config.toml", ["--project", str(site)]
    planted: list[int] = []
    real_loads = tomllib.loads

    def plant(text: str, *args: object, **kwargs: object) -> dict[str, object]:
        result: dict[str, object] = real_loads(text, *args, **kwargs)  # type: ignore[arg-type]
        if not planted:  # le texte est validé après le contrôle du lien, avant l'écriture
            planted.append(1)
            path.unlink(missing_ok=True)
            path.symlink_to(victime)
        return result

    monkeypatch.setattr(tomllib, "loads", plant)
    capsys.readouterr()
    code = run(["roles", "set", "developer", "codex", *extra])
    err = capsys.readouterr().err
    assert planted, "le test n'a pas posé le lien"
    assert victime.read_text() == "VICTIME\n"
    assert "Traceback" not in err
    assert code in (0, 1)
    if code == 1:
        assert "Refusé : " in err


# --- critère 3 : une erreur d'écriture est un refus, avec le nom du fichier ---------------


@pytest.mark.skipif(ROOT_USER, reason="root ignore les droits")
def test_critere_3_dossier_de_l_usine_en_lecture_seule_est_refuse_avec_le_nom_du_fichier(
    usine_toml: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    usine_toml.parent.mkdir(parents=True)
    usine_toml.parent.chmod(0o555)
    try:
        err = refused(capsys, ["roles", "set", "developer", "codex"])
    finally:
        usine_toml.parent.chmod(0o755)
    assert "config.toml" in err
    assert list(usine_toml.parent.iterdir()) == []


@pytest.mark.skipif(ROOT_USER, reason="root ignore les droits")
def test_critere_3_dossier_du_projet_en_lecture_seule_est_refuse_avec_le_nom_du_fichier(
    site: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (site / ".factory").mkdir()
    (site / ".factory").chmod(0o555)
    try:
        err = refused(capsys, ["roles", "set", "developer", "codex", "--project", str(site)])
    finally:
        (site / ".factory").chmod(0o755)
    assert "config.toml" in err
    assert list((site / ".factory").iterdir()) == []


@pytest.mark.skipif(ROOT_USER, reason="root ignore les droits")
@pytest.mark.parametrize("command", SET_OU_RESET)
def test_critere_3_fichier_en_lecture_seule_est_refuse_et_reste_inchange(
    usine_toml: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    usine_toml.parent.mkdir(parents=True)
    usine_toml.write_text('[roles.developer]\ntool = "agy"\ntimeout_minutes = 30\n')
    usine_toml.chmod(0o444)
    before = usine_toml.read_bytes()
    try:
        err = refused(capsys, ["roles", *command])
    finally:
        usine_toml.chmod(0o644)
    assert "config.toml" in err
    assert usine_toml.read_bytes() == before


def test_critere_3_dossier_factory_remplace_par_un_fichier_est_refuse_sans_traceback(
    site: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (site / ".factory").write_text("pas un dossier\n")
    err = refused(capsys, ["roles", "set", "developer", "codex", "--project", str(site)])
    assert "config.toml" in err or ".factory" in err


# --- critère 4 : vault.set_config refuse U+2028 et U+2029 ---------------------------------


@pytest.mark.parametrize("char", [" ", " "])
def test_critere_4_set_config_refuse_les_separateurs_de_ligne_unicode(
    usine_toml: Path, char: str
) -> None:
    vault.set_config("vault", "/coffre")
    before = usine_toml.read_bytes()
    with pytest.raises(ValueError):
        vault.set_config("vault", f"/co{char}ffre")
    assert usine_toml.read_bytes() == before


def test_critere_4_set_config_accepte_un_chemin_avec_accent(usine_toml: Path) -> None:
    vault.set_config("vault", "/café/été")
    assert tomllib.loads(usine_toml.read_text())["vault"] == "/café/été"


# --- critère 5 : un config.toml de projet qui est un dossier -------------------------------


@pytest.mark.parametrize("command", SET_OU_RESET)
def test_critere_5_set_et_reset_refusent_un_config_toml_projet_dossier(
    site: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    fichier = site / ".factory" / "config.toml"
    fichier.mkdir(parents=True)
    assert str(fichier) in refused(capsys, ["roles", *command, "--project", str(site)])
    assert fichier.is_dir() and list(fichier.iterdir()) == []


# --- notes 07 : aides sûres -----------------------------------------------------------------


def test_note_07_ecriture_atomique_ferme_le_descripteur_si_fdopen_echoue(tmp_path: Path) -> None:
    """Protection déjà en place : le test est vert ; retirer `os.close(fd)` le met au rouge."""
    ouverts: list[int] = []
    real = tempfile.mkstemp

    def espion(*args: object, **kwargs: object) -> tuple[int, str]:
        fd, name = real(*args, **kwargs)  # type: ignore[call-overload]
        ouverts.append(fd)
        return fd, name

    def boom(*args: object, **kwargs: object) -> object:
        raise OSError("fdopen refusé")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tempfile, "mkstemp", espion)
        patch.setattr(os, "fdopen", boom)
        with pytest.raises(OSError):
            safe_io.write_text_atomic(tmp_path / "a.txt", "x")
    assert len(ouverts) == 1
    with pytest.raises(OSError):
        os.fstat(ouverts[0])
    assert list(tmp_path.iterdir()) == []


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="FIFO indisponible")
def test_note_07_read_text_safe_refuse_une_fifo_qui_a_un_ecrivain_et_des_donnees(
    tmp_path: Path,
) -> None:
    """Prouve `S_ISREG` : sans ce contrôle, la lecture non bloquante rendrait « x = 1 »."""
    fifo = tmp_path / "config.toml"
    os.mkfifo(fifo)
    lecteur = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
    ecrivain = os.open(fifo, os.O_WRONLY)
    try:
        os.write(ecrivain, b"x = 1\n")
        assert stat.S_ISFIFO(fifo.stat().st_mode)
        assert safe_io.read_text_safe(fifo) is None
    finally:
        os.close(ecrivain)
        os.close(lecteur)


# --- notes 09 : lecture sûre des empreintes et de la table --------------------------------

CONTENU = '[roles.reviewer]\ntool = "agy"\n'


def projet_config(site: Path) -> Path:
    return site / ".factory" / "config.toml"


def test_note_09_empreinte_distingue_absent_non_regulier_lien_et_trop_gros(
    site: Path, tmp_path: Path
) -> None:
    config = projet_config(site)
    absent = roles_store.fingerprint(site)
    config.mkdir(parents=True)
    assert roles_store.fingerprint(site) != absent  # « ! » contre « - »
    config.rmdir()
    config.write_text(CONTENU)
    normal = roles_store.fingerprint(site)
    copie = tmp_path / "copie.toml"
    copie.write_text(CONTENU)
    config.unlink()
    config.symlink_to(copie)
    assert roles_store.fingerprint(site) != normal  # un lien n'est jamais suivi
    config.unlink()
    config.write_text(CONTENU + "# " + "x" * (safe_io.MAX_BYTES + 10) + "\n")
    assert roles_store.fingerprint(site) not in (normal, absent)  # au-delà de 1 Mio


@pytest.mark.skipif(ROOT_USER, reason="root ignore les droits")
def test_note_09_empreinte_d_un_fichier_illisible_est_distincte_sans_exception(site: Path) -> None:
    config = projet_config(site)
    config.parent.mkdir()
    absent = roles_store.fingerprint(site)
    config.write_text(CONTENU)
    normal = roles_store.fingerprint(site)
    config.chmod(0)
    try:
        illisible = roles_store.fingerprint(site)
    finally:
        config.chmod(0o600)
    assert illisible not in (absent, normal)


@pytest.mark.parametrize("forme", ["lien", "gros"])
def test_note_09_roles_refuse_une_table_de_projet_lien_ou_trop_grosse(
    site: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], forme: str
) -> None:
    config = projet_config(site)
    config.parent.mkdir()
    if forme == "lien":
        copie = tmp_path / "copie.toml"
        copie.write_text(CONTENU)
        config.symlink_to(copie)
    else:
        config.write_text(CONTENU + "# " + "x" * (safe_io.MAX_BYTES + 10) + "\n")
    assert str(config) in refused(capsys, ["roles", "--project", str(site)])


@pytest.mark.skipif(ROOT_USER, reason="root ignore les droits")
def test_note_09_empreinte_cli_d_un_fichier_illisible_differe_du_fichier_lisible(
    site: Path,
) -> None:
    cible = site / ".codex" / "config.toml"
    cible.parent.mkdir()
    cible.write_text("a = 1\n")
    lisible = gitops.cli_config_fingerprint(site)
    cible.chmod(0)
    try:
        assert gitops.cli_config_fingerprint(site) != lisible
    finally:
        cible.chmod(0o600)


# --- notes 09 : `next` refuse un passage quand la référence a changé ------------------------


def faire_passage(env: Env, capsys: pytest.CaptureFixture[str]) -> None:
    delegate_pass(env, capsys, stream=codex_stream("RAPPORT"), last_message="RAPPORT")


def next_cli(env: Env, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    capsys.readouterr()
    code = run(["next", "demo", "--project", str(env.project)])
    sortie = capsys.readouterr()
    return code, sortie.out + sortie.err


def changer(env: Env, genre: str) -> Callable[[], None]:
    """Modifie une des trois références ; rend la fonction qui annule le changement."""
    if genre == "usine":
        path = env.config
    elif genre == "projet":
        path = env.project / ".factory" / "config.toml"
    elif genre == "codex":
        path = env.project / ".codex" / "config.toml"
    else:
        gitdir = Path(git(env.project, "rev-parse", "--absolute-git-dir"))
        path = gitdir / "info" / "exclude"
    avant = path.read_text() if path.exists() else None
    path.parent.mkdir(parents=True, exist_ok=True)
    mauvais = '\n[roles.reviewer]\ntool = "agy"\n' if genre in ("usine", "projet") else "# agent\n"
    path.write_text((avant or "") + mauvais)

    def annuler() -> None:
        if avant is None:
            path.unlink()
        else:
            path.write_text(avant)

    return annuler


@pytest.mark.parametrize("genre", ["usine", "projet", "codex", "exclude"])
def test_note_09_next_refuse_de_demarrer_un_passage_apres_un_changement_et_demande_d_annuler(
    world8: Env, capsys: pytest.CaptureFixture[str], genre: str
) -> None:
    faire_passage(world8, capsys)
    gitdir = Path(git(world8.project, "rev-parse", "--absolute-git-dir"))
    fichier = gitdir / "factory" / "snapshot.json"
    annuler = changer(world8, genre)
    reference = fichier.read_bytes()
    code, out = next_cli(world8, capsys)
    assert code == 1, out
    assert "annul" in out.lower()
    assert "Traceback" not in out
    assert fichier.read_bytes() == reference  # la référence n'est pas blanchie
    annuler()
    code, out = next_cli(world8, capsys)
    assert code == 0, out


def test_note_09_next_accepte_une_premiere_fois_sans_reference(
    world8: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    """Contrôle : sans instantané, `next` démarre même si la table existe."""
    world8.config.parent.mkdir(parents=True, exist_ok=True)
    world8.config.write_text(CONTENU)
    code, out = next_cli(world8, capsys)
    assert code == 0, out


def test_note_09_changement_de_ticket_par_un_vrai_next_prend_la_nouvelle_reference(
    world8: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    faire_passage(world8, capsys)
    feature = world8.project / "docs" / "features" / "demo"
    ticket = feature / "tickets" / "01-ticket.md"
    ticket.write_text(ticket.read_text().replace("Status: in-progress", "Status: done"))
    write_ticket(feature, T("02"))
    (feature / "state.json").write_text(
        json.dumps({"feature": "demo", "tickets": {"01": {"phase": "done"}}})
    )
    git(world8.project, "add", "-A")
    git(world8.project, "commit", "-q", "-m", "ticket 01 terminé")
    world8.config.write_text(world8.config.read_text() + '\n[roles.reviewer]\ntool = "agy"\n')
    code, out = next_cli(world8, capsys)
    assert code == 0, out
    pris = snapshot.load(world8.project)
    assert pris is not None and pris.ticket == "02"
    assert pris.roles_config == roles_store.fingerprint(world8.project)


def test_note_09_instantane_garde_la_reference_seulement_pour_la_meme_fonctionnalite(
    world8: Env,
) -> None:
    racine = usine(world8)
    premier = snapshot.take(world8.project, "demo", "01", "factory-developer", racine)
    world8.config.parent.mkdir(parents=True, exist_ok=True)
    world8.config.write_text(CONTENU)
    meme = snapshot.take(world8.project, "demo", "01", "factory-developer", racine)
    assert meme.roles_config == premier.roles_config  # même fonctionnalité, même ticket
    autre = snapshot.take(world8.project, "autre", "01", "factory-developer", racine)
    assert autre.roles_config != premier.roles_config  # même numéro, autre fonctionnalité
    assert autre.roles_config == roles_store.fingerprint(world8.project)


def test_note_09_empreinte_absent_contre_non_regulier_par_la_cli(
    world8: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    faire_passage(world8, capsys)
    implement(world8)
    (world8.project / ".factory" / "config.toml").mkdir()  # absent (« - ») devient « ! »
    code, out = advance_cli(world8, capsys)
    assert code != 0, out
    assert "rôles" in out


# --- notes 11-1 : plafond de la configuration des CLI ---------------------------------------


def test_note_11_next_refuse_un_dossier_codex_d_un_gigaoctet(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    gros = world.project / ".codex" / "gros.bin"
    gros.parent.mkdir()
    with gros.open("wb") as handle:
        handle.truncate(1 << 30)  # fichier creux : aucun bloc sur le disque
    refused(capsys, ["next", "demo", "--project", str(world.project)])


def test_note_11_next_refuse_vingt_mille_fichiers_sous_agents(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    dossier = world.project / ".agents" / "skills"
    dossier.mkdir(parents=True)
    for i in range(20_000):
        (dossier / f"s{i}.md").write_bytes(b"")
    refused(capsys, ["next", "demo", "--project", str(world.project)])


def test_note_11_next_accepte_une_petite_configuration_codex(
    world: Env, capsys: pytest.CaptureFixture[str]
) -> None:
    petit = world.project / ".codex" / "config.toml"
    petit.parent.mkdir()
    petit.write_text("a = 1\n")
    assert run(["next", "demo", "--project", str(world.project)]) == 0
    capsys.readouterr()


# --- notes 10 : journal, délais, variable du socket, réponse imbriquée ---------------------


def test_note_10_journal_impossible_a_ouvrir_donne_1_sans_rapport_et_leve_le_verrou(
    world: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Prouve le `except OSError` de `LocalLauncher.launch` (mutation : le retirer)."""
    ready(world, capsys, stream=codex_stream("R"), last_message="R")
    claim = ["claim", "--tool", "claude-code", "--model", "opus", "--project", str(world.project)]
    assert run(claim) == 0
    real_open = os.open

    def echec(path: object, *args: object, **kwargs: object) -> int:
        texte = str(path)
        if texte.endswith(".log") and "/.factory/delegate/" in texte:
            raise OSError("disque plein")
        return real_open(path, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr("factory.runner.os.open", echec)
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert "Traceback" not in out
    assert reports(world) == []
    courant = lock.read(world.project)
    assert courant is not None and not courant.delegation


def test_note_10_drain_unlink_du_journal_en_erreur_tue_le_groupe_et_leve_une_erreur(
    tmp_path: Path,
) -> None:
    """`unlink` dans le même `try` que `os.open` : un dossier à la place du journal."""
    journal = tmp_path / "run.log"
    journal.mkdir()
    debut = time.monotonic()
    with pytest.raises(OSError):
        run_bounded(
            tmp_path,
            ["/bin/sh", "-c", "sleep 30"],
            stdin=None,
            env=dict(os.environ),
            timeout_s=4,
            log_path=journal,
        )
    assert time.monotonic() - debut < 3, "le groupe n'a pas été tué par `drain`"


def test_note_10_echange_avec_un_courtier_qui_goutte_a_goutte_a_une_echeance_totale(
    tmp_path: Path,
    sock_dir: Path,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    arret = threading.Event()
    chemin = sock_dir / "g.sock"
    serveur = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    serveur.bind(str(chemin))
    serveur.listen(1)

    def goutte() -> None:
        try:
            conn, _ = serveur.accept()
        except OSError:
            return
        with conn:
            conn.recv(65536)
            while not arret.is_set():
                try:
                    conn.sendall(b"x")  # jamais de fin de ligne
                except OSError:
                    return
                time.sleep(0.1)

    threading.Thread(target=goutte, daemon=True).start()
    monkeypatch.setattr(launch, "timeout_seconds", lambda setting: 0.6)
    monkeypatch.setattr(launch, "SOCKET_MARGIN_S", 0.0, raising=False)
    resultats: list[launch.LaunchResult] = []
    fil = threading.Thread(
        target=lambda: resultats.append(
            launch.SocketLauncher(str(chemin)).launch(spec_for(tmp_path))
        ),
        daemon=True,
    )
    fil.start()
    fil.join(timeout=4)
    arret.set()
    serveur.close()
    assert not fil.is_alive(), "chaque morceau reçu remet le délai à zéro"
    assert resultats[0].outcome.status == "error" and not resultats[0].outcome.report


def test_note_10_variable_du_socket_definie_mais_vide_donne_1_sans_lancement_local(
    world: Env, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    ready(world, capsys, stream=codex_stream("R"), last_message="R")
    monkeypatch.setenv("FACTORY_DELEGATE_SOCKET", "")
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert "Traceback" not in out
    assert calls(world) == [], "la CLI locale a été lancée malgré la variable vide"
    assert reports(world) == []


def test_note_10_from_env_ne_rend_jamais_le_lanceur_local_pour_une_variable_vide() -> None:
    try:
        lanceur = launch.from_env({"FACTORY_DELEGATE_SOCKET": ""})
    except Exception:  # un refus par exception reste un refus
        return
    assert not isinstance(lanceur, launch.LocalLauncher)


PROFOND = b"[" * 100_000 + b"]" * 100_000 + b"\n"


def test_note_10_parse_reply_rend_un_json_tres_imbrique_en_broker_error() -> None:
    with pytest.raises(launch.BrokerError):
        launch.parse_reply(PROFOND, "codex")


def test_note_10_reponse_tres_imbriquee_du_courtier_donne_1_sans_rapport(
    world: Env,
    capsys: pytest.CaptureFixture[str],
    broker: Callable[..., Broker],  # noqa: F811
) -> None:
    ready(world, capsys)
    broker(PROFOND)
    code, out = delegate(world, capsys)
    assert code == 1, out
    assert "Traceback" not in out
    assert reports(world) == []
