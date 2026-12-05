"""Mémoire Obsidian de l'usine (v2, ticket 13) : un coffre de notes, dans un dépôt git privé.

Les LLM lisent et écrivent le coffre comme des fichiers, sans plugin. Le journal de chaque
dépôt reste la source de l'état du travail : la note du projet pointe vers lui.
Emplacement : variable FACTORY_VAULT, sinon `vault = "..."` dans
`$XDG_CONFIG_HOME/agentic-factory/config.toml` (défaut : `~/.config`).
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

from factory import gitops

LESSONS = "Leçons.md"
IDEAS = "Idées.md"
PROJECTS = "Projets"
_NOTES = {
    "Accueil.md": (
        "# Mémoire de l'agentic factory\n\n"
        "- [[Leçons]] : ce que l'usine a appris, une leçon par ligne, avec sa source.\n"
        "- [[Idées]] : idées de sites, une par ligne.\n"
        "- `Projets/` : une note par projet (statut, décisions, synthèses).\n\n"
        "Le journal `docs/journal.md` de chaque dépôt reste la source de l'état du travail.\n"
    ),
    LESSONS: "# Leçons\n\n",
    IDEAS: "# Idées de sites\n\n",
}


def _config_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "agentic-factory" / "config.toml"


def location() -> Path | None:
    """Coffre configuré, ou None."""
    env = os.environ.get("FACTORY_VAULT")
    if env:
        return Path(env).expanduser()
    config = _config_file()
    if not config.exists():
        return None
    value = tomllib.loads(config.read_text(encoding="utf-8")).get("vault")
    return Path(value).expanduser() if isinstance(value, str) and value else None


def _configure(vault: Path) -> None:
    config = _config_file()
    config.parent.mkdir(parents=True, exist_ok=True)
    escaped = str(vault).replace("\\", "\\\\").replace('"', '\\"')
    config.write_text(f'vault = "{escaped}"\n', encoding="utf-8")


def project_note(vault: Path, project: Path) -> Path:
    """Note du projet, créée si elle manque."""
    note = vault / PROJECTS / f"{project.name}.md"
    if not note.exists():
        note.parent.mkdir(parents=True, exist_ok=True)
        note.write_text(
            f"# {project.name}\n\n"
            "Statut : en cours\n"
            f"Dépôt : `{project}`\n"
            f"Journal : `{project / 'docs/journal.md'}` (source de l'état du travail)\n\n"
            "## Décisions\n\n## Synthèses\n",
            encoding="utf-8",
        )
    return note


def init(vault: Path, projects: list[Path]) -> list[Path]:
    """Pose le coffre (jamais d'écrasement), l'enregistre dans la configuration."""
    vault = vault.expanduser().resolve()
    vault.mkdir(parents=True, exist_ok=True)
    if not (vault / ".git").exists():
        gitops.git(vault, "init", "-q")
    written = []
    for name, text in _NOTES.items():
        path = vault / name
        if not path.exists():
            path.write_text(text, encoding="utf-8")
            written.append(path)
    (vault / PROJECTS).mkdir(exist_ok=True)
    written.extend(project_note(vault, p.resolve()) for p in projects)
    _configure(vault)
    return written


def record_synthesis(project: Path, text: str) -> Path | None:
    """Ajoute la synthèse à la note du projet ; None si aucun coffre n'est configuré."""
    vault = location()
    if vault is None or not vault.is_dir():
        return None
    note = project_note(vault, project)
    with note.open("a", encoding="utf-8") as handle:
        handle.write(f"\n{text.rstrip()}\n")
    return note
