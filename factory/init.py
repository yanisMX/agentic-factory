"""factory init : gabarits de documentation et tickets du socle, sans jamais écraser."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from factory.snapshot import DEFAULT_FACTORY_ROOT

TEMPLATES = DEFAULT_FACTORY_ROOT / "templates"
# fichier du projet → gabarit
BASE_FILES = {
    "docs/architecture.md": "project-architecture.md",
    "docs/standards.md": "project-standards.md",
    "docs/features/socle/architecture.md": "feature-architecture.md",
    "docs/features/socle/tickets/00-socle.md": "tickets/00-socle.md",
    "Makefile": "Makefile.bootstrap",
}
EXISTING_FILES = {
    "docs/features/socle/tickets/01-documenter-existant.md": "tickets/01-documenter-existant.md",
}
# Profil light (ticket 52) : socle Python posé directement, sans fonctionnalité socle.
LIGHT_FILES = {
    "docs/architecture.md": "project-architecture.md",
    "docs/standards.md": "project-standards.md",
    "Makefile": "python/Makefile",
    ".github/workflows/ci.yml": "python/ci.yml",
    "pyproject.toml": "python/pyproject.toml.tmpl",
    ".gitleaks.toml": "python/gitleaks.toml.tmpl",
    ".gitignore": "python/gitignore.tmpl",
    "src/{{package}}/__init__.py": "python/init.py.tmpl",
    "src/{{package}}/core.py": "python/core.py.tmpl",
    "src/{{package}}/cli.py": "python/cli.py.tmpl",
    "tests/test_socle.py": "python/test_socle.py.tmpl",
}
_NOT_A_PROJECT = {".git", ".gitignore", ".DS_Store"}


class InitError(Exception):
    """Initialisation impossible (profil light sur un projet existant)."""


@dataclass(frozen=True)
class InitReport:
    existing_project: bool
    created: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)


def is_existing_project(project: Path) -> bool:
    """Vrai si le dossier contient autre chose que Git, un README ou une licence."""
    for entry in project.iterdir():
        name = entry.name
        if name in _NOT_A_PROJECT or name.upper().startswith(("README", "LICENSE")):
            continue
        if name == "docs" and not any(p.is_file() for p in entry.rglob("*")):
            continue
        return True
    return False


def init(project: Path, light: bool = False) -> InitReport:
    project.mkdir(parents=True, exist_ok=True)
    existing = is_existing_project(project)
    if light and existing:
        raise InitError(
            "init --light ne s'applique qu'à un projet neuf ; pour un projet existant, "
            "lancer factory init (ticket de documentation de l'existant)"
        )
    values = {"{{name}}": project.name, "{{package}}": package_name(project.name)}
    files = dict(LIGHT_FILES if light else BASE_FILES)
    if existing:
        files.update(EXISTING_FILES)
    report = InitReport(existing_project=existing)
    for rel_template, template in files.items():
        rel = _fill(rel_template, values)
        target = project / rel
        if target.exists() or target.is_symlink():
            report.skipped.append(rel)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        text = (TEMPLATES / template).read_text(encoding="utf-8")
        target.write_text(_fill(text, values), encoding="utf-8")
        report.created.append(rel)
    return report


def package_name(folder: str) -> str:
    """Nom de paquet Python dérivé du dossier : minuscules, autre caractère → « _ »."""
    name = re.sub(r"[^a-z0-9]+", "_", folder.lower()).strip("_") or "app"
    return f"p_{name}" if name[0].isdigit() else name


def _fill(text: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        text = text.replace(key, value)
    return text
