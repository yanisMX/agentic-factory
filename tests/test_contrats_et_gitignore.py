"""Ticket 01 (roles-multi-outils) : contrats d'imports et dossier .factory ignoré."""

from __future__ import annotations

import shutil
import subprocess
import sys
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


@pytest.mark.parametrize("module", ["subprocess", "os", "socket", "pathlib", "io", "tempfile"])
def test_critere_1_roles_refuse_chaque_import_d_entree_sortie(tmp_path: Path, module: str) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/roles.py", f"import {module}\n")
    assert _lint(copie).returncode != 0


@pytest.mark.parametrize("rel", PURS + ("factory/tools/codex.py",))
def test_critere_1_chaque_module_pur_refuse_os(tmp_path: Path, rel: str) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, rel, "import os\n")
    assert _lint(copie).returncode != 0


@pytest.mark.parametrize("rel", PURS)
def test_critere_1_un_module_pur_sans_entree_sortie_passe(tmp_path: Path, rel: str) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, rel, "import json\n")
    result = _lint(copie)
    assert result.returncode == 0, result.stdout + result.stderr


def test_critere_2_socket_est_confine_a_launch(tmp_path: Path) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/launch.py", "import socket\n")
    result = _lint(copie)
    assert result.returncode == 0, result.stdout + result.stderr
    _ecrire(copie, "factory/cli.py", "import socket\n")
    assert _lint(copie).returncode != 0


def test_critere_2_socket_refuse_dans_un_autre_module(tmp_path: Path) -> None:
    copie = _copie(tmp_path)
    _ecrire(copie, "factory/delegate.py", "import socket\n")
    assert _lint(copie).returncode != 0


def test_critere_4_les_contrats_restent_verts_sur_le_depot() -> None:
    # make check enchaîne lint-imports ; lancer make check ici relancerait pytest.
    result = _lint(ROOT)
    assert result.returncode == 0, result.stdout + result.stderr


def _ignore(project: Path) -> subprocess.CompletedProcess[str]:
    return run(["git", "check-ignore", ".factory/x"], project)


def test_critere_3_le_gitignore_de_l_usine_liste_factory() -> None:
    assert _ignore(ROOT).returncode == 0


@pytest.mark.parametrize(
    "profil", [[], ["--light"], ["--site", "demo"], ["--socle", "--repo", "a/b"]]
)
def test_critere_3_factory_init_ignore_factory_dans_un_projet_neuf(
    tmp_path: Path, profil: list[str]
) -> None:
    project = tmp_path / "neuf"
    project.mkdir()
    run(["git", "init", "-q"], project)
    result = run(
        [sys.executable, "-m", "factory", "init", "--project", str(project), *profil], ROOT
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert _ignore(project).returncode == 0
