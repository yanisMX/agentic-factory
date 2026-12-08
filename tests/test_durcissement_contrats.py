"""Ticket 13 (roles-multi-outils) : durcissement des contrats d'imports et du gabarit full."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PURS = ("factory/roles.py", "factory/prompt.py", "factory/tools/__init__.py")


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


NOUVEAUX_PURS = ("shutil", "http", "urllib", "ssl", "asyncio", "socketserver", "multiprocessing")
RESEAU = ("http", "urllib", "ssl", "socketserver")
MODULES_PURS = PURS + ("factory/tools/codex.py", "factory/tools/agy.py", "factory/tools/claude.py")


@pytest.mark.parametrize("module", NOUVEAUX_PURS)
@pytest.mark.parametrize("rel", MODULES_PURS)
def test_critere_1_module_pur_refuse_import_direct(tmp_path: Path, rel: str, module: str) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, rel, f"import {module}\n")
    assert _lint(copie).returncode != 0


@pytest.mark.parametrize(
    "source", ["from http.server import HTTPServer\n", "import urllib.request\n"]
)
def test_critere_1_sous_module_refuse_aussi(tmp_path: Path, source: str) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/roles.py", source)
    assert _lint(copie).returncode != 0


@pytest.mark.parametrize("module", RESEAU)
@pytest.mark.parametrize("rel", ["factory/cli.py", "factory/delegate.py", "factory/machine.py"])
def test_critere_2_reseau_refuse_hors_launch(tmp_path: Path, rel: str, module: str) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, rel, f"import {module}\n")
    assert _lint(copie).returncode != 0


@pytest.mark.parametrize("module", RESEAU)
def test_critere_2_launch_peut_importer_le_reseau(tmp_path: Path, module: str) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/launch.py", f"import {module}\n")
    result = _lint(copie)
    assert result.returncode == 0, result.stdout + result.stderr


def test_critere_3_import_indirect_vers_vault_refuse(tmp_path: Path) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/roles.py", "import factory.vault\n")
    assert _lint(copie).returncode != 0


@pytest.mark.parametrize("rel", ["factory/roles.py", "factory/tools/codex.py"])
def test_critere_3_import_indirect_de_shutil_refuse(tmp_path: Path, rel: str) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/aide_es.py", "import shutil\n")
    _ecrire(copie, rel, "import factory.aide_es\n")
    assert _lint(copie).returncode != 0


def test_critere_3_import_indirect_du_reseau_refuse(tmp_path: Path) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/aide_reseau.py", "import urllib.request\n")
    _ecrire(copie, "factory/cli.py", "import factory.aide_reseau\n")
    assert _lint(copie).returncode != 0


def test_critere_5_la_configuration_porte_les_listes_et_le_depot_reste_vert() -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text())
    contrats = config["tool"]["importlinter"]["contracts"]
    interdits = {m for c in contrats for m in c.get("forbidden_modules", [])}
    assert set(NOUVEAUX_PURS) <= interdits
    result = _lint(ROOT)
    assert result.returncode == 0, result.stdout + result.stderr


def test_critere_4_factory_init_full_ignore_env_et_factory(tmp_path: Path) -> None:
    project = tmp_path / "neuf"
    project.mkdir()
    run(["git", "init", "-q"], project)
    result = run([sys.executable, "-m", "factory", "init", "--project", str(project)], ROOT)
    assert result.returncode == 0, result.stdout + result.stderr
    assert run(["git", "check-ignore", ".env"], project).returncode == 0
    assert run(["git", "check-ignore", ".factory/x"], project).returncode == 0
