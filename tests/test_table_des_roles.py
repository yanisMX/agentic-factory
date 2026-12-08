"""Table des rôles : factory roles, roles set, roles reset, roles.resolve/validate (ticket 03)."""

from __future__ import annotations

import json
import os
import tomllib
from pathlib import Path

import pytest

from factory import roles, vault
from factory.cli import main
from factory.machine import ROLES

DEFAUT = roles.RoleSetting("claude-code", None, None, 60, "défaut")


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


def table(capsys: pytest.CaptureFixture[str], *extra: str) -> dict[str, dict[str, object]]:
    capsys.readouterr()
    assert run(["roles", "--json", *extra]) == 0
    return {row["role"]: row for row in json.loads(capsys.readouterr().out)}


# --- critères 1 et 5 : affichage et défauts


def test_critere_5_sans_table_chaque_role_vaut_claude_code_par_defaut(
    capsys: pytest.CaptureFixture[str],
) -> None:
    rows = table(capsys)
    assert set(rows) == set(ROLES)
    for row in rows.values():
        assert row["tool"] == "claude-code"
        assert row["model"] is None
        assert row["effort"] is None
        assert row["timeout_minutes"] == 60
        assert row["source"] == "défaut"


def test_critere_1_roles_affiche_une_ligne_par_role_avec_la_source(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert run(["roles", "set", "reviewer", "codex", "--model", "gpt-6-sol"]) == 0
    capsys.readouterr()
    assert run(["roles"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    for role in ROLES:
        assert sum(line.lstrip().startswith(role + " ") for line in lines) == 1
    reviewer = next(ln for ln in lines if ln.lstrip().startswith("reviewer "))
    assert "codex/gpt-6-sol" in reviewer and "60" in reviewer and "usine" in reviewer
    developer = next(ln for ln in lines if ln.lstrip().startswith("developer "))
    assert "claude-code" in developer and "défaut" in developer


def test_critere_1_json_donne_la_meme_table(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(["roles", "set", "developer", "agy", "--effort", "high"]) == 0
    row = table(capsys)["developer"]
    assert (row["tool"], row["effort"], row["source"]) == ("agy", "high", "usine")


# --- critère 2 : écriture


def test_critere_2_roles_set_ecrit_la_section_de_l_usine_et_garde_le_reste(
    usine_toml: Path,
) -> None:
    usine_toml.parent.mkdir(parents=True)
    usine_toml.write_text('vault = "/x"\n\n[autre]\nk = 1\n', encoding="utf-8")
    argv = ["roles", "set", "developer", "agy", "--model", "m1", "--effort", "high"]
    assert run([*argv, "--timeout-minutes", "30"]) == 0
    doc = tomllib.loads(usine_toml.read_text(encoding="utf-8"))
    assert doc["vault"] == "/x" and doc["autre"] == {"k": 1}
    assert doc["roles"]["developer"] == {
        "tool": "agy",
        "model": "m1",
        "effort": "high",
        "timeout_minutes": 30,
    }


def test_critere_2_roles_set_ne_remplace_que_le_bloc_du_role(usine_toml: Path) -> None:
    assert run(["roles", "set", "developer", "agy"]) == 0
    assert run(["roles", "set", "reviewer", "codex"]) == 0
    assert run(["roles", "set", "developer", "codex", "--model", "z"]) == 0
    doc = tomllib.loads(usine_toml.read_text(encoding="utf-8"))
    assert doc["roles"]["reviewer"]["tool"] == "codex"
    assert doc["roles"]["developer"]["tool"] == "codex"
    assert doc["roles"]["developer"]["model"] == "z"


def test_critere_2_avec_project_ecrit_le_fichier_du_projet(site: Path, usine_toml: Path) -> None:
    assert run(["roles", "set", "reviewer", "codex", "--project", str(site)]) == 0
    doc = tomllib.loads((site / ".factory" / "config.toml").read_text(encoding="utf-8"))
    assert doc["roles"]["reviewer"]["tool"] == "codex"
    assert not usine_toml.exists()


# --- critères 3 et 4 : refus, fichier inchangé


@pytest.mark.parametrize(
    "argv",
    [
        ["roles", "set", "inconnu", "codex"],
        ["roles", "set", "developer", "vim"],
        ["roles", "set", "developer", "agy", "--effort", "minimal"],
        ["roles", "set", "developer", "codex", "--effort", "minimal"],
        ["roles", "set", "developer", "agy", "--timeout-minutes", "0"],
        ["roles", "set", "developer", "agy", "--timeout-minutes", "-5"],
    ],
)
def test_critere_3_un_reglage_refuse_laisse_le_fichier_inchange(
    argv: list[str], usine_toml: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    usine_toml.parent.mkdir(parents=True)
    usine_toml.write_text('vault = "/x"\n', encoding="utf-8")
    capsys.readouterr()
    assert run(argv) != 0
    captured = capsys.readouterr()
    assert (captured.out + captured.err).strip()
    assert usine_toml.read_text(encoding="utf-8") == 'vault = "/x"\n'


@pytest.mark.parametrize(
    "option,valeur",
    [
        ("--model", "a\nb"),
        ("--model", 'a"b'),
        ("--model", "a]b"),
        ("--model", "a b"),
        ("--model", "x" * 101),
        ("--effort", "high\n[roles.x]"),
        ("--effort", 'hi"gh'),
    ],
)
def test_critere_4_un_modele_ou_effort_hors_motif_est_refuse(
    option: str, valeur: str, usine_toml: Path
) -> None:
    assert run(["roles", "set", "developer", "agy", option, valeur]) != 0
    assert not usine_toml.exists()


def test_critere_4_validate_accepte_le_motif_et_refuse_le_reste() -> None:
    roles.validate("developer", "agy", "gemini-4.x:y/z", "high", 10)
    roles.validate("developer", "agy", "x" * 100, None, None)
    with pytest.raises(roles.RoleError):
        roles.validate("developer", "agy", "x" * 101, None, None)
    with pytest.raises(roles.RoleError):
        roles.validate("developer", "agy", "m\n", None, None)


@pytest.mark.parametrize(
    "role,tool,effort,minutes",
    [
        ("inconnu", "agy", None, None),
        ("developer", "vim", None, None),
        ("developer", "codex", "minimal", None),
        ("developer", "agy", "minimal", None),
        ("developer", "agy", None, 0),
    ],
)
def test_critere_3_validate_refuse(
    role: str, tool: str, effort: str | None, minutes: int | None
) -> None:
    with pytest.raises(roles.RoleError):
        roles.validate(role, tool, None, effort, minutes)


# --- critères 5 et 6 : resolve


def test_critere_5_resolve_sans_document_donne_le_defaut_a_chaque_role() -> None:
    result = roles.resolve({}, {})
    assert dict(result) == {role: DEFAUT for role in ROLES}


def test_critere_6_resolve_la_section_du_projet_remplace_toute_l_entree_de_l_usine() -> None:
    usine = {"roles": {"developer": {"tool": "agy", "model": "m", "effort": "high"}}}
    projet = {"roles": {"developer": {"tool": "codex"}}}
    result = roles.resolve(usine, projet)
    assert result["developer"] == roles.RoleSetting("codex", None, None, 60, "projet")
    assert roles.resolve(usine, {})["developer"] == roles.RoleSetting(
        "agy", "m", "high", 60, "usine"
    )


def test_critere_6_cli_le_projet_ne_melange_aucun_champ_de_l_usine(
    site: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(["roles", "set", "developer", "agy", "--model", "m", "--effort", "high"]) == 0
    assert run(["roles", "set", "developer", "codex", "--project", str(site)]) == 0
    row = table(capsys, "--project", str(site))["developer"]
    assert (row["tool"], row["model"], row["effort"], row["source"]) == (
        "codex",
        None,
        None,
        "projet",
    )
    assert table(capsys)["developer"]["tool"] == "agy"


# --- critère 7 : reset


def test_critere_7_reset_retire_la_section_et_retombe_sur_le_niveau_inferieur(
    site: Path, usine_toml: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(["roles", "set", "developer", "agy"]) == 0
    assert run(["roles", "set", "developer", "codex", "--project", str(site)]) == 0
    assert run(["roles", "reset", "developer", "--project", str(site)]) == 0
    assert table(capsys, "--project", str(site))["developer"]["source"] == "usine"
    assert run(["roles", "reset", "developer"]) == 0
    assert table(capsys)["developer"]["source"] == "défaut"
    assert "developer" not in tomllib.loads(usine_toml.read_text(encoding="utf-8")).get("roles", {})


# --- critère 8 : vault.set_config avant les tables


def test_critere_8_set_config_ecrit_la_cle_avant_le_premier_en_tete(usine_toml: Path) -> None:
    usine_toml.parent.mkdir(parents=True)
    usine_toml.write_text('[roles.developer]\ntool = "agy"\n', encoding="utf-8")
    vault.set_config("vault", "/coffre")
    doc = tomllib.loads(usine_toml.read_text(encoding="utf-8"))
    assert doc["vault"] == "/coffre"
    assert doc["roles"]["developer"] == {"tool": "agy"}


def test_critere_8_roles_set_puis_vault_init_donnent_la_bonne_valeur(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(["roles", "set", "developer", "agy"]) == 0
    coffre = tmp_path / "coffre"
    assert run(["vault", "init", str(coffre)]) == 0
    assert vault.config_value("vault") == str(coffre.resolve())
    assert table(capsys)["developer"]["tool"] == "agy"


# --- régressions de la revue 1


def test_critere_2_project_avant_set_ecrit_le_projet_et_pas_l_usine(
    site: Path, usine_toml: Path
) -> None:
    assert run(["roles", "--project", str(site), "set", "reviewer", "codex"]) == 0
    assert tomllib.loads((site / ".factory" / "config.toml").read_text())["roles"]["reviewer"]
    assert not usine_toml.exists()


def test_critere_7_project_avant_reset_retire_le_bloc_du_projet(
    site: Path, usine_toml: Path
) -> None:
    assert run(["roles", "set", "reviewer", "codex", "--project", str(site)]) == 0
    assert run(["roles", "set", "reviewer", "agy"]) == 0
    before = usine_toml.read_text()
    assert run(["roles", "--project", str(site), "reset", "reviewer"]) == 0
    assert "roles" not in tomllib.loads((site / ".factory" / "config.toml").read_text())
    assert usine_toml.read_text() == before


@pytest.mark.parametrize("option", ["--model=-x", "--effort=-high"])
def test_critere_4_une_valeur_qui_commence_par_un_tiret_est_refusee(
    usine_toml: Path, option: str
) -> None:
    assert run(["roles", "set", "reviewer", "codex"]) == 0
    before = usine_toml.read_text()
    assert run(["roles", "set", "developer", "codex", option]) != 0
    assert usine_toml.read_text() == before


@pytest.mark.parametrize(
    "header",
    ["[ roles.developer ]", '[roles."developer"]', "[roles.developer] # principal"],
)
def test_critere_2_un_en_tete_variante_est_remplace_sans_doublon(
    usine_toml: Path, header: str
) -> None:
    usine_toml.parent.mkdir(parents=True, exist_ok=True)
    usine_toml.write_text(f'{header}\ntool = "codex"\n', encoding="utf-8")
    assert run(["roles", "set", "developer", "agy"]) == 0
    doc = tomllib.loads(usine_toml.read_text())
    assert doc["roles"]["developer"]["tool"] == "agy"


@pytest.mark.parametrize("body", ['tool = "codex"\ntimeout_minutes = "x"', 'tool = "vim"'])
def test_critere_3_une_valeur_invalide_du_fichier_est_refusee_sans_traceback(
    usine_toml: Path, capsys: pytest.CaptureFixture[str], body: str
) -> None:
    usine_toml.parent.mkdir(parents=True, exist_ok=True)
    usine_toml.write_text(f"[roles.developer]\n{body}\n", encoding="utf-8")
    capsys.readouterr()
    assert run(["roles"]) == 1
    assert "Refusé" in capsys.readouterr().err


def test_critere_7_reset_d_un_role_inconnu_est_refuse_fichier_inchange(usine_toml: Path) -> None:
    assert run(["roles", "set", "reviewer", "codex"]) == 0
    before = usine_toml.read_text()
    assert run(["roles", "reset", "inconnu"]) != 0
    assert usine_toml.read_text() == before


def test_critere_7_reset_sans_bloc_ne_cree_aucun_fichier(site: Path) -> None:
    assert run(["roles", "reset", "developer", "--project", str(site)]) == 0
    assert not (site / ".factory" / "config.toml").exists()
