"""Ticket 15 (roles-multi-outils) : contrats d'imports et secrets ignorés, au complet."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

RESEAU_AUTRE = ("smtplib", "ftplib", "poplib", "imaplib", "xmlrpc", "webbrowser")
ECHAPPEMENT = ("importlib", "ctypes", "concurrent")
MODULES_FACTORY = (
    "factory/cli.py",
    "factory/delegate.py",
    "factory/machine.py",
    "factory/roles.py",
)
MODULES_PURS = (
    "factory/roles.py",
    "factory/prompt.py",
    "factory/tools/__init__.py",
    "factory/tools/codex.py",
)


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)


def _copie(tmp_path: Path) -> Path:
    shutil.copytree(
        ROOT / "factory", tmp_path / "factory", ignore=shutil.ignore_patterns("__pycache__")
    )
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    return tmp_path


def _lint(cwd: Path) -> subprocess.CompletedProcess[str]:
    return run([str(Path(sys.executable).parent / "lint-imports")], cwd)


def _ecrire(copie: Path, rel: str, source: str) -> None:
    cible = copie / rel
    cible.parent.mkdir(parents=True, exist_ok=True)
    cible.write_text(source)
    for dossier in cible.relative_to(copie).parents:
        if dossier.name and not (copie / dossier / "__init__.py").exists():
            (copie / dossier / "__init__.py").write_text("")


def _casses(result: subprocess.CompletedProcess[str]) -> list[str]:
    """Noms des contrats cassés, lus dans la sortie de lint-imports."""
    lignes = (result.stdout + result.stderr).splitlines()
    return [ligne for ligne in lignes if " BROKEN" in ligne]


@pytest.mark.parametrize("module", RESEAU_AUTRE)
@pytest.mark.parametrize("rel", MODULES_FACTORY)
def test_critere_1_autre_module_reseau_refuse_hors_launch(
    tmp_path: Path, rel: str, module: str
) -> None:
    """Critères 1 ou 2, et critère 3 : la sortie nomme le contrat cassé."""
    copie = _copie(tmp_path)
    _ecrire(copie, rel, f"import {module}\n")
    result = _lint(copie)
    assert result.returncode != 0
    assert any("réseau" in nom for nom in _casses(result)), result.stdout


@pytest.mark.parametrize("module", RESEAU_AUTRE)
def test_critere_1_launch_peut_importer_les_autres_modules_reseau(
    tmp_path: Path, module: str
) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/launch.py", f"import {module}\n")
    result = _lint(copie)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("module", ECHAPPEMENT)
@pytest.mark.parametrize("rel", MODULES_PURS)
def test_critere_2_module_d_evasion_refuse_dans_les_modules_purs(
    tmp_path: Path, rel: str, module: str
) -> None:
    """Critères 1 ou 2, et critère 3 : la sortie nomme le contrat cassé."""
    copie = _copie(tmp_path)
    _ecrire(copie, rel, f"import {module}\n")
    result = _lint(copie)
    assert result.returncode != 0
    assert any("pur" in nom for nom in _casses(result)), result.stdout


@pytest.mark.parametrize("module", ["concurrent.futures", "importlib.util"])
def test_critere_2_sous_module_d_evasion_refuse(tmp_path: Path, module: str) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/tools/agy.py", f"import {module}\n")
    result = _lint(copie)
    assert result.returncode != 0
    assert any("pur" in nom for nom in _casses(result)), result.stdout


@pytest.mark.parametrize("module", ["urllib", "http", "ssl", "socketserver"])
def test_critere_3_reseau_refuse_nomme_le_contrat_reseau_seul(tmp_path: Path, module: str) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/aide_reseau.py", f"import {module}\n")
    _ecrire(copie, "factory/cli.py", "import factory.aide_reseau\n")
    result = _lint(copie)
    assert result.returncode != 0
    casses = _casses(result)
    assert len(casses) == 1 and "réseau" in casses[0], result.stdout


def test_critere_3_import_pur_refuse_nomme_le_contrat_pur(tmp_path: Path) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/roles.py", "import shutil\n")
    result = _lint(copie)
    assert result.returncode != 0
    assert any("purs" in nom for nom in _casses(result)), result.stdout


def test_critere_4_le_cas_reseau_ne_passe_plus_par_machine(tmp_path: Path) -> None:
    """Un module que roles et tools n'importent pas ne casse que le contrat réseau."""
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/cli.py", "import http.client\n")
    result = _lint(copie)
    casses = _casses(result)
    assert len(casses) == 1 and "réseau" in casses[0], result.stdout


@pytest.mark.parametrize("source", ["import urllib.request\n", "from urllib import request\n"])
def test_critere_5_launch_peut_importer_un_sous_module_reseau(tmp_path: Path, source: str) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/launch.py", source)
    result = _lint(copie)
    assert result.returncode == 0, result.stdout + result.stderr


def test_critere_5_launch_importe_un_sous_module_et_cli_reste_refuse(tmp_path: Path) -> None:
    """Critère 5 : l'exemption de launch couvre les sous-modules, et elle seule."""
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/launch.py", "import urllib.request\nimport xmlrpc.client\n")
    assert _lint(copie).returncode == 0
    _ecrire(copie, "factory/cli.py", "import xmlrpc.client\n")
    result = _lint(copie)
    assert result.returncode != 0
    assert any("réseau" in nom for nom in _casses(result)), result.stdout


def test_critere_4_un_module_hors_roles_et_tools_ne_casse_que_le_contrat_reseau(
    tmp_path: Path,
) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/aide_reseau.py", "import smtplib\n")
    _ecrire(copie, "factory/cli.py", "import factory.aide_reseau\n")
    casses = _casses(_lint(copie))
    assert len(casses) == 1 and "réseau" in casses[0], casses


VARIANTES = (".env", ".env.local", ".env.production")


def _init_ignore(tmp_path: Path, args: list[str]) -> Path:
    projet = tmp_path / "neuf"
    projet.mkdir()
    run(["git", "init", "-q"], projet)
    result = run([sys.executable, "-m", "factory", "init", *args, "--project", str(projet)], ROOT)
    assert result.returncode == 0, result.stdout + result.stderr
    return projet


@pytest.mark.parametrize(
    "args",
    [[], ["--light"], ["--site", "monsite"], ["--socle", "--repo", "moi/socle"]],
    ids=["full", "light", "site", "socle"],
)
def test_critere_6_init_ignore_env_et_variantes_par_profil(tmp_path: Path, args: list[str]) -> None:
    projet = _init_ignore(tmp_path, args)
    for nom in VARIANTES:
        verdict = run(["git", "check-ignore", nom], projet)
        assert verdict.returncode == 0, f"{nom} non ignoré par le profil {args}"


@pytest.mark.parametrize(
    "args",
    [[], ["--light"], ["--site", "monsite"], ["--socle", "--repo", "moi/socle"]],
    ids=["full", "light", "site", "socle"],
)
def test_critere_6_env_example_n_est_pas_ignore_par_profil(tmp_path: Path, args: list[str]) -> None:
    """Critère 6 : `.env.example` reste versionné, `.env*` reste ignoré."""
    projet = _init_ignore(tmp_path, args)
    verdict = run(["git", "check-ignore", ".env.example"], projet)
    assert verdict.returncode != 0, f".env.example ignoré par le profil {args}: {verdict.stdout}"
    for nom in VARIANTES:
        assert run(["git", "check-ignore", nom], projet).returncode == 0, nom


def test_critere_6_site_neuf_indexe_env_example(tmp_path: Path) -> None:
    """Critère 6 : après `init --site`, `git add -A` indexe `.env.example`."""
    projet = _init_ignore(tmp_path, ["--site", "monsite"])
    assert (projet / ".env.example").exists()
    run(["git", "add", "-A"], projet)
    indexes = run(["git", "ls-files"], projet).stdout.splitlines()
    assert ".env.example" in indexes


def test_critere_7_le_depot_actuel_respecte_les_contrats_complets() -> None:
    import tomllib

    config = tomllib.loads((ROOT / "pyproject.toml").read_text())
    contrats = config["tool"]["importlinter"]["contracts"]
    interdits = {m for c in contrats for m in c.get("forbidden_modules", [])}
    assert set(RESEAU_AUTRE + ECHAPPEMENT) <= interdits
    result = _lint(ROOT)
    assert result.returncode == 0, result.stdout + result.stderr
