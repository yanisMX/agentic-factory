"""factory init : gabarits de documentation et tickets du socle, sans jamais écraser."""

from __future__ import annotations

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
    if light:
        raise NotImplementedError
    existing = is_existing_project(project)
    files = dict(BASE_FILES)
    if existing:
        files.update(EXISTING_FILES)
    report = InitReport(existing_project=existing)
    for rel, template in files.items():
        target = project / rel
        if target.exists() or target.is_symlink():
            report.skipped.append(rel)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((TEMPLATES / template).read_text(encoding="utf-8"), encoding="utf-8")
        report.created.append(rel)
    return report
