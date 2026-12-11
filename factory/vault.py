"""Mémoire Obsidian de l'usine (v2, ticket 13) : un coffre de notes, dans un dépôt git privé.

Les LLM lisent et écrivent le coffre comme des fichiers, sans plugin. Le journal de chaque
dépôt reste la source de l'état du travail : la note du projet pointe vers lui.
Emplacement : variable FACTORY_VAULT, sinon `vault = "..."` dans
`$XDG_CONFIG_HOME/agentic-factory/config.toml` (défaut : `~/.config`).
"""

from __future__ import annotations

import hashlib
import os
import re
import tomllib
import unicodedata
from datetime import date
from pathlib import Path

from factory import gitops

LESSONS = "Leçons.md"
IDEAS = "Idées.md"
PREFS = "Préférences.md"
PROJECTS = "Projets"
_NOTES = {
    "Accueil.md": (
        "# Mémoire de l'agentic factory\n\n"
        "- [[Leçons]] : ce que l'usine a appris, une leçon par ligne, avec sa source.\n"
        "- [[Idées]] : idées de sites, une par ligne.\n"
        "- [[Préférences]] : tes choix, datés ; un choix remplacé reste barré.\n"
        "- `Projets/` : une note par projet (statut, décisions, synthèses).\n\n"
        "Le journal `docs/journal.md` de chaque dépôt reste la source de l'état du travail.\n"
    ),
    LESSONS: "# Leçons\n\n",
    IDEAS: "# Idées de sites\n\n",
    PREFS: (
        "# Préférences\n\n"
        "Tes choix, écrits par les projets et lus par tous. Un choix remplacé reste barré.\n\n"
    ),
}


def _config_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "agentic-factory" / "config.toml"


def location() -> Path | None:
    """Coffre configuré, ou None."""
    env = os.environ.get("FACTORY_VAULT")
    if env:
        return Path(env).expanduser()
    value = config_value("vault")
    return Path(value).expanduser() if value else None


def config_dir() -> Path:
    """Dossier de configuration de l'usine (celui de config.toml)."""
    return _config_file().parent


def config_value(key: str) -> str | None:
    """Valeur texte d'une clé de premier niveau de config.toml, ou None."""
    config = _config_file()
    if not config.exists():
        return None
    value = tomllib.loads(config.read_text(encoding="utf-8")).get(key)
    return value if isinstance(value, str) and value else None


def set_config(key: str, value: str) -> None:
    """Écrit une clé de premier niveau de config.toml et garde les autres."""
    if any(unicodedata.category(c) in ("Zl", "Zp") for c in value) or any(
        unicodedata.category(c) == "Cc" and c != "\t" for c in value
    ):
        raise ValueError("valeur refusée : caractère de contrôle")
    config = _config_file()
    config.parent.mkdir(parents=True, exist_ok=True)
    old = config.read_text(encoding="utf-8").splitlines() if config.exists() else []
    head = next((i for i, line in enumerate(old) if line.lstrip().startswith("[")), len(old))
    top = [line for line in old[:head] if not re.match(rf"^\s*{re.escape(key)}\s*=", line)]
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    new = [*top, f'{key} = "{escaped}"', *([""] if old[head:] else []), *old[head:]]
    config.write_text("\n".join(new) + "\n", encoding="utf-8")


def _configure(vault: Path) -> None:
    set_config("vault", str(vault))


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


# --- Boucle des leçons : un site écrit, l'usine traite (skill learn) ----------------------

_SHA = re.compile(r"^[0-9a-f]{7,40}$")
_OPEN = "- [ ] "
_DONE = "- [x] "


class LessonError(Exception):
    """Leçon refusée : pas de coffre, leçon inconnue, ou commit mal formé."""


def _one_line(value: str) -> str:
    return " ".join(value.replace("|", "/").split())


def _lessons_file() -> Path:
    vault = location()
    if vault is None or not vault.is_dir():
        raise LessonError("aucun coffre configuré : factory vault init <chemin>")
    path = vault / LESSONS
    if not path.exists():
        path.write_text(_NOTES[LESSONS], encoding="utf-8")
    return path


def _lesson_id(body: str) -> str:
    return hashlib.sha1(body.encode("utf-8")).hexdigest()[:6]


def add_lesson(project: Path, feature: str, finding: str, fix: str) -> Path:
    """Ajoute une leçon ouverte (case à cocher) à Leçons.md : date, source, constat, correction."""
    path = _lessons_file()
    source = f"[{_one_line(project.name)}/{_one_line(feature)}]"
    line = f"{_OPEN}{date.today():%Y-%m-%d} {source} {_one_line(finding)} → {_one_line(fix)}\n"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(line)
    return path


def open_lessons() -> list[tuple[str, str]]:
    """Leçons ouvertes : (identifiant, texte)."""
    text = _lessons_file().read_text(encoding="utf-8")
    bodies = [line[len(_OPEN) :] for line in text.splitlines() if line.startswith(_OPEN)]
    return [(_lesson_id(body), body) for body in bodies]


def close_lesson(ident: str, sha: str) -> str:
    """Coche la leçon et note le commit de l'usine qui la règle."""
    if not _SHA.match(sha):
        raise LessonError(f"commit « {sha} » mal formé : 7 à 40 caractères hexadécimaux")
    path = _lessons_file()
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    for index, line in enumerate(lines):
        body = line[len(_OPEN) :].rstrip("\n")
        if line.startswith(_OPEN) and _lesson_id(body) == ident:
            lines[index] = f"{_DONE}{body} — réglé par {sha}\n"
            path.write_text("".join(lines), encoding="utf-8")
            return body
    raise LessonError(f"aucune leçon ouverte {ident} : factory lessons les liste")


# --- Préférences de l'utilisateur : écrites par les projets, lues par tous ----------------


def _prefs_file() -> Path:
    vault = location()
    if vault is None or not vault.is_dir():
        raise LessonError("aucun coffre configuré : factory vault init <chemin>")
    path = vault / PREFS
    if not path.exists():
        path.write_text(_NOTES[PREFS], encoding="utf-8")
    return path


def active_prefs() -> list[tuple[str, str]]:
    """Préférences en vigueur : (identifiant, texte). Les remplacées sont barrées."""
    text = _prefs_file().read_text(encoding="utf-8")
    bodies = [line[2:] for line in text.splitlines() if line.startswith("- ") and "~~" not in line]
    return [(_lesson_id(body), body) for body in bodies]


def add_pref(project: Path, choice: str, replaces: str | None = None) -> str:
    """Ajoute une préférence datée ; replaces barre l'ancienne et pointe vers la nouvelle."""
    path = _prefs_file()
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    body = f"{date.today():%Y-%m-%d} [{_one_line(project.name)}] {_one_line(choice)}"
    new = _lesson_id(body)
    if replaces is not None:
        for index, line in enumerate(lines):
            old = line[2:].rstrip("\n")
            if line.startswith("- ") and "~~" not in line and _lesson_id(old) == replaces:
                lines[index] = f"- ~~{old}~~ → remplacée par {new}\n"
                break
        else:
            raise LessonError(f"aucune préférence en vigueur {replaces} : factory prefs les liste")
    lines.append(f"- {body}\n")
    path.write_text("".join(lines), encoding="utf-8")
    return new
