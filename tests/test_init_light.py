"""Ticket 52 — factory init --light : socle Python posé sans agent."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from factory.init import InitError, init

ROOT = Path(__file__).resolve().parent.parent
FILES = [
    "Makefile",
    ".github/workflows/ci.yml",
    "pyproject.toml",
    ".gitleaks.toml",
    ".gitignore",
    "tests/test_socle.py",
    "docs/architecture.md",
    "docs/standards.md",
]


def test_projet_neuf_recoit_le_socle(tmp_path: Path) -> None:
    project = tmp_path / "Mon-Outil 2"
    project.mkdir()
    report = init(project, light=True)
    for rel in [*FILES, "src/mon_outil_2/__init__.py", "src/mon_outil_2/core.py"]:
        assert (project / rel).is_file(), rel
        assert rel in report.created
    assert not (project / "docs" / "features" / "socle").exists()
    assert "lint-imports" in (project / "Makefile").read_text()
    pyproject = (project / "pyproject.toml").read_text()
    assert 'root_package = "mon_outil_2"' in pyproject
    assert "mon_outil_2.core" in pyproject
    assert "{{" not in pyproject


def test_projet_existant_refuse(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("print(1)\n")
    with pytest.raises(InitError, match="factory init"):
        init(tmp_path, light=True)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["app.py"]


def test_la_cli_affiche_la_suite(tmp_path: Path) -> None:
    project = tmp_path / "outil"
    project.mkdir()
    result = subprocess.run(
        [sys.executable, "-m", "factory", "init", "--light", "--project", str(project)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "uv sync" in result.stdout and "make check" in result.stdout
