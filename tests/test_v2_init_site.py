"""v2, ticket 08 : point de départ « site » (factory init --site)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from factory.cli import main

E2E = os.environ.get("FACTORY_SITE_E2E") == "1"


def init_site(project: Path, name: str = "demo") -> int:
    return main(["init", "--site", name, "--project", str(project)])


def run(project: Path, *cmd: str) -> None:
    result = subprocess.run(cmd, cwd=project, capture_output=True, text=True, check=False)
    assert result.returncode == 0, (
        f"{' '.join(cmd)}\n{result.stdout[-3000:]}{result.stderr[-3000:]}"
    )


@pytest.mark.skipif(not E2E, reason="réseau et ~2 min : lancer avec FACTORY_SITE_E2E=1")
def test_critere_1_make_check_passe_dans_le_projet_pose(tmp_path: Path) -> None:
    project = tmp_path / "demo"
    project.mkdir()
    assert init_site(project) == 0
    run(project, "git", "init", "-q")
    run(project, "uv", "sync")
    run(project, "npm", "install", "--prefix", "web", "--no-audit", "--no-fund")
    run(project, "make", "check")
    run(project, "make", "build")


def test_critere_2_le_projet_contient_le_socle_d_un_site(tmp_path: Path) -> None:
    project = tmp_path / "demo"
    project.mkdir()
    assert init_site(project) == 0
    for rel in (
        "Dockerfile",
        "demo.caddy",
        ".github/workflows/ci.yml",
        "AGENTS.md",
        "Makefile",
        "pyproject.toml",
        "web/package.json",
        "web/components.json",
        "web/src/App.test.tsx",
    ):
        assert (project / rel).is_file(), rel
    health_tests = (project / "tests" / "test_health.py").read_text()
    assert '"/health"' in health_tests
    package = (project / "web" / "package.json").read_text()
    for dependency in (
        "react",
        "vite",
        "tailwindcss",
        "motion",
        "vitest",
        "@testing-library/react",
    ):
        assert f'"{dependency}"' in package, dependency
    agents = (project / "AGENTS.md").read_text()
    assert "factory claim" in agents and "docs/journal.md" in agents


def test_critere_3_un_dossier_non_vide_est_refuse_sans_rien_ecrire(tmp_path: Path) -> None:
    project = tmp_path / "demo"
    project.mkdir()
    (project / "main.py").write_text("print('déjà là')\n")
    assert init_site(project) == 1
    assert sorted(p.name for p in project.iterdir()) == ["main.py"]
