"""Ticket 14 (roles-multi-outils) : durcissement de la table des rôles."""

from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path

import pytest
from conftest import ProjectFactory, T

from factory import roles, tools, vault
from factory.cli import main

ARCHITECTURE = Path(__file__).parent.parent / "docs/features/roles-multi-outils/architecture.md"


@pytest.fixture
def usine_toml() -> Path:
    return Path(os.environ["XDG_CONFIG_HOME"]) / "agentic-factory" / "config.toml"


@pytest.fixture
def site(tmp_path: Path) -> Path:
    project = tmp_path / "atelier"
    project.mkdir()
    return project


def run(argv: list[str]) -> int:
    try:
        return main(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 1


def refused(capsys: pytest.CaptureFixture[str], argv: list[str]) -> str:
    """Lance la CLI, exige « Refusé : » et le code 1, rend la sortie d'erreur."""
    capsys.readouterr()
    assert run(argv) == 1
    err = capsys.readouterr().err
    assert "Refusé : " in err
    assert "Traceback" not in err
    return err


def write(path: Path, content: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")


# --- critère 1 : durée maximale de 1440 minutes


@pytest.mark.parametrize("minutes", ["1441", "99999999999"])
def test_critere_1_roles_set_refuse_une_duree_au_dessus_de_24_h(
    usine_toml: Path, capsys: pytest.CaptureFixture[str], minutes: str
) -> None:
    assert run(["roles", "set", "reviewer", "codex"]) == 0
    before = usine_toml.read_text()
    refused(capsys, ["roles", "set", "developer", "agy", "--timeout-minutes", minutes])
    assert usine_toml.read_text() == before


def test_critere_1_roles_set_accepte_exactement_24_h(usine_toml: Path) -> None:
    assert run(["roles", "set", "developer", "agy", "--timeout-minutes", "1440"]) == 0
    assert tomllib.loads(usine_toml.read_text())["roles"]["developer"]["timeout_minutes"] == 1440


def test_critere_1_une_duree_trop_longue_lue_dans_un_fichier_est_refusee(
    usine_toml: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(usine_toml, '[roles.developer]\ntool = "agy"\ntimeout_minutes = 1441\n')
    refused(capsys, ["roles"])


def test_critere_1_validate_refuse_plus_de_1440_minutes() -> None:
    roles.validate("developer", "agy", None, None, 1440)
    with pytest.raises(roles.RoleError):
        roles.validate("developer", "agy", None, None, 1441)


# --- critère 2 : jamais d'écriture à travers un lien symbolique


@pytest.mark.parametrize("command", [["set", "developer", "codex"], ["reset", "developer"]])
def test_critere_2_un_fichier_projet_lien_symbolique_n_est_pas_ecrit(
    site: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    cible = tmp_path / "autre-outil.toml"
    write(cible, 'autre = "valeur"\n\n[roles.developer]\ntool = "agy"\n')
    lien = site / ".factory" / "config.toml"
    lien.parent.mkdir()
    lien.symlink_to(cible)
    before = cible.read_text()
    refused(capsys, ["roles", command[0], *command[1:], "--project", str(site)])
    assert cible.read_text() == before
    assert lien.is_symlink()


@pytest.mark.parametrize("command", [["set", "developer", "codex"], ["reset", "developer"]])
def test_critere_2_un_fichier_usine_lien_symbolique_n_est_pas_ecrit(
    usine_toml: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    cible = tmp_path / "autre-outil.toml"
    write(cible, '[roles.developer]\ntool = "agy"\n')
    usine_toml.parent.mkdir(parents=True)
    usine_toml.symlink_to(cible)
    before = cible.read_text()
    refused(capsys, ["roles", *command])
    assert cible.read_text() == before


# --- critère 3 : un config.toml illisible donne « Refusé : » avec le nom du fichier


CASSES = {
    "toml": b"[roles.developer\n",
    "utf8": b'[roles.developer]\ntool = "\xff\xfe"\n',
}


@pytest.mark.parametrize("kind", list(CASSES))
def test_critere_3_roles_refuse_un_config_toml_invalide_en_nommant_le_fichier(
    usine_toml: Path, capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    write(usine_toml, CASSES[kind])
    assert str(usine_toml) in refused(capsys, ["roles"])


@pytest.mark.parametrize("kind", list(CASSES))
def test_critere_3_roles_refuse_un_config_toml_de_projet_invalide(
    site: Path, capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    fichier = site / ".factory" / "config.toml"
    write(fichier, CASSES[kind])
    assert str(fichier) in refused(capsys, ["roles", "--project", str(site)])


@pytest.mark.parametrize("kind", list(CASSES))
def test_critere_3_next_refuse_un_config_toml_invalide_en_nommant_le_fichier(
    make_project: ProjectFactory, capsys: pytest.CaptureFixture[str], kind: str
) -> None:
    project = make_project(T("01"))
    fichier = project / ".factory" / "config.toml"
    write(fichier, CASSES[kind])
    assert str(fichier) in refused(capsys, ["next", "demo", "--project", str(project)])


def test_critere_3_un_config_toml_illisible_est_refuse_sans_traceback(
    usine_toml: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(usine_toml, '[roles.developer]\ntool = "agy"\n')
    usine_toml.chmod(0)
    try:
        if os.access(usine_toml, os.R_OK):
            pytest.skip("lecture permise malgré chmod 0 (utilisateur root)")
        assert str(usine_toml) in refused(capsys, ["roles"])
    finally:
        usine_toml.chmod(0o600)


def test_critere_3_un_config_toml_dossier_est_refuse_sans_traceback(
    usine_toml: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    usine_toml.mkdir(parents=True)
    refused(capsys, ["roles"])


# --- critère 4 : forme non reconnue (table en ligne sous [roles])


FORME_EN_LIGNE = '[roles]\ndeveloper = { tool = "codex" }\n'


@pytest.mark.parametrize("command", [["reset", "developer"], ["set", "developer", "agy"]])
def test_critere_4_une_table_en_ligne_est_refusee_fichier_inchange(
    usine_toml: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    write(usine_toml, FORME_EN_LIGNE)
    refused(capsys, ["roles", *command])
    assert usine_toml.read_text() == FORME_EN_LIGNE


def test_critere_4_une_table_en_ligne_du_projet_est_refusee_fichier_inchange(
    site: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    fichier = site / ".factory" / "config.toml"
    write(fichier, FORME_EN_LIGNE)
    refused(capsys, ["roles", "reset", "developer", "--project", str(site)])
    assert fichier.read_text() == FORME_EN_LIGNE


# --- critère 5 : un modèle ou un effort qui n'est pas une chaîne


@pytest.mark.parametrize("ligne", ["model = 5", "effort = 5", "model = true", "effort = []"])
def test_critere_5_un_modele_ou_effort_non_texte_du_fichier_est_refuse(
    usine_toml: Path, capsys: pytest.CaptureFixture[str], ligne: str
) -> None:
    write(usine_toml, f'[roles.developer]\ntool = "codex"\n{ligne}\n')
    refused(capsys, ["roles"])


def test_critere_5_resolve_refuse_un_modele_non_texte() -> None:
    doc = {"roles": {"developer": {"tool": "codex", "model": 5}}}
    with pytest.raises(roles.RoleError):
        roles.resolve(doc, {})


# --- critère 6 : deux --project différents


@pytest.mark.parametrize("command", [["set", "developer", "codex"], ["reset", "developer"]])
def test_critere_6_deux_project_differents_sont_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    refused(capsys, ["roles", "--project", str(a), *command, "--project", str(b)])
    assert not (a / ".factory").exists() and not (b / ".factory").exists()


def test_critere_6_le_meme_project_deux_fois_est_accepte(site: Path) -> None:
    argv = ["roles", "--project", str(site), "set", "developer", "codex", "--project", str(site)]
    assert run(argv) == 0
    assert (site / ".factory" / "config.toml").is_file()


# --- critère 7 : set_config refuse un caractère de contrôle


@pytest.mark.parametrize("value", ["/coffre\nautre = 1", "/cof\x00fre", "/c\x7ffre"])
def test_critere_7_set_config_refuse_un_caractere_de_controle(usine_toml: Path, value: str) -> None:
    write(usine_toml, 'vault = "/ancien"\n')
    with pytest.raises(ValueError):
        vault.set_config("vault", value)
    assert usine_toml.read_text() == 'vault = "/ancien"\n'


def test_critere_7_set_config_accepte_un_chemin_normal(usine_toml: Path) -> None:
    vault.set_config("vault", "/coffre avec espace/é")
    assert tomllib.loads(usine_toml.read_text(encoding="utf-8"))["vault"] == "/coffre avec espace/é"


# --- critère 8 : le motif seul refuse le tiret en tête, même si l'outil admet la valeur


def test_critere_8_un_effort_admis_par_l_outil_mais_prefixe_d_un_tiret_est_refuse(
    usine_toml: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(tools.EFFORTS, "codex", (*tools.EFFORTS["codex"], "-high"))
    roles.validate("developer", "codex", None, "high", None)  # la constante admet bien le reste
    assert run(["roles", "set", "reviewer", "codex"]) == 0
    before = usine_toml.read_text()
    refused(capsys, ["roles", "set", "developer", "codex", "--effort=-high"])
    assert usine_toml.read_text() == before
    with pytest.raises(roles.RoleError):
        roles.validate("developer", "codex", None, "-high", None)


def test_critere_8_un_effort_admis_prefixe_d_un_tiret_est_refuse_a_la_lecture(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(tools.EFFORTS, "codex", (*tools.EFFORTS["codex"], "-high"))
    with pytest.raises(roles.RoleError):
        roles.resolve({"roles": {"developer": {"tool": "codex", "effort": "-high"}}}, {})


# --- critère 9 : l'entrée du ticket 04 est sous « Changements d'architecture »


def test_critere_9_l_entree_du_ticket_04_suit_celles_du_ticket_03() -> None:
    text = ARCHITECTURE.read_text(encoding="utf-8")
    lines = text.splitlines()
    section = lines.index("## Changements d'architecture")
    questions = lines.index("## Questions ouvertes")
    ticket_03 = [i for i, ln in enumerate(lines) if re.match(r"- Ticket 03", ln)]
    ticket_04 = [
        i for i, ln in enumerate(lines) if re.match(r"- Ticket 04 : `machine.role_of`", ln)
    ]
    assert len(ticket_04) == 1
    assert section < max(ticket_03) < ticket_04[0] < questions


# --- correction de la review 14-1


@pytest.mark.parametrize("command", [["set", "developer", "codex"], ["reset", "developer"]])
def test_critere_3_set_et_reset_refusent_un_config_toml_non_utf8(
    usine_toml: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    contenu = b'[a]\nb = "\xff"\n'
    write(usine_toml, contenu)
    assert str(usine_toml) in refused(capsys, ["roles", *command])
    assert usine_toml.read_bytes() == contenu


@pytest.mark.parametrize("command", [["set", "developer", "codex"], ["reset", "developer"]])
def test_critere_3_set_et_reset_refusent_un_config_toml_dossier(
    usine_toml: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    usine_toml.mkdir(parents=True)
    assert str(usine_toml) in refused(capsys, ["roles", *command])


@pytest.mark.parametrize("command", [["set", "developer", "codex"], ["reset", "developer"]])
def test_critere_3_set_et_reset_refusent_un_config_toml_projet_non_utf8(
    site: Path, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    fichier = site / ".factory" / "config.toml"
    write(fichier, b'[a]\nb = "\xff"\n')
    assert str(fichier) in refused(capsys, ["roles", *command, "--project", str(site)])


def test_critere_4_reset_avec_roles_non_table_est_refuse_fichier_inchange(
    usine_toml: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(usine_toml, "roles = 5\n")
    refused(capsys, ["roles", "reset", "developer"])
    assert usine_toml.read_text() == "roles = 5\n"


def test_critere_3_next_refuse_un_config_toml_usine_invalide(
    make_project: ProjectFactory, usine_toml: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    project = make_project(T("01"))
    write(usine_toml, b"[roles.developer\n")
    assert str(usine_toml) in refused(capsys, ["next", "demo", "--project", str(project)])
