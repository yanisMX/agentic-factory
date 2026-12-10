"""Adaptateur fichiers de la table des rôles : config.toml de l'usine et du projet (ticket 03)."""

from __future__ import annotations

import hashlib
import os
import re
import tomllib
from collections.abc import Mapping
from pathlib import Path

from factory import roles, safe_io, vault
from factory.roles import RoleSetting, RoleTable


def _factory_file() -> Path:
    return vault.config_dir() / "config.toml"


def _project_file(project: Path) -> Path:
    return project / ".factory" / "config.toml"


def _read_text(path: Path) -> str:
    """Texte du fichier, lu sans suivre de lien (bornée à 1 Mio) ; refus nommé sinon."""
    text = safe_io.read_text_safe(path)
    if text is None:  # lien, FIFO, dossier, trop gros, illisible ou non UTF-8
        raise roles.RoleError(
            f"{path} : fichier illisible (lien, non régulier, trop gros ou non UTF-8)"
        )
    return text


def _read(path: Path) -> dict[str, object]:
    if not path.exists() and not path.is_symlink():
        return {}
    try:
        return tomllib.loads(_read_text(path))
    except tomllib.TOMLDecodeError as exc:
        raise roles.RoleError(f"{path} : fichier illisible ({exc})") from exc


def load(project: Path | None) -> RoleTable:
    """Table résolue : usine, puis surcharge de <projet>/.factory/config.toml."""
    project_doc = _read(_project_file(project)) if project is not None else {}
    return roles.resolve(_read(_factory_file()), project_doc)


def _without_block(text: str, role: str) -> str:
    out: list[str] = []
    skipping = False
    for line in text.splitlines():
        if re.match(r"^\s*\[", line):
            skipping = (
                re.fullmatch(
                    rf"\s*\[\s*roles\s*\.\s*[\"']?{re.escape(role)}[\"']?\s*\]\s*(#.*)?", line
                )
                is not None
            )
        if not skipping:
            out.append(line)
    return "\n".join(out).rstrip("\n")


def _write(role: str, block: str, project: Path | None) -> Path:
    path = _project_file(project) if project is not None else _factory_file()
    if path.is_symlink():
        raise roles.RoleError(f"{path} : écriture refusée, c'est un lien symbolique")
    if project is not None and path.parent.is_symlink():  # C13 : .factory redirigerait l'écriture
        raise roles.RoleError(f"{path} : écriture refusée, .factory est un lien symbolique")
    exists = path.exists()
    old = _read_text(path) if exists else ""
    if exists and not os.access(path, os.W_OK):
        raise roles.RoleError(f"{path} : écriture refusée, fichier en lecture seule")
    kept = _without_block(old, role)
    parts = [p for p in (kept, block.rstrip("\n")) if p]
    text = "\n\n".join(parts) + "\n" if parts else ""
    try:  # le texte doit rester du TOML valide, avec au plus le bloc voulu
        written = tomllib.loads(text).get("roles", {})
    except tomllib.TOMLDecodeError as exc:
        raise roles.RoleError(f"{path} : écriture refusée, TOML invalide ({exc})") from exc
    if not isinstance(written, Mapping):
        raise roles.RoleError(f"{path} : écriture refusée, [roles] non reconnu")
    if (role in written) != bool(block):
        raise roles.RoleError(f"{path} : écriture refusée, bloc [roles.{role}] non reconnu")
    if not block and text.strip() == old.strip():
        return path  # rien à retirer : aucun fichier écrit
    try:  # remplace le fichier sans suivre un lien posé entre le contrôle et l'écriture
        safe_io.write_text_atomic(path, text)
    except OSError as exc:
        raise roles.RoleError(f"{path} : écriture impossible ({exc})") from exc
    return path


def set_role(role: str, setting: RoleSetting, project: Path | None) -> Path:
    """Remplace le seul bloc [roles.<rôle>] ; rend le chemin écrit."""
    roles.validate(role, setting.tool, setting.model, setting.effort, setting.timeout_minutes)
    lines = [f"[roles.{role}]", f'tool = "{setting.tool}"']
    if setting.model:
        lines.append(f'model = "{setting.model}"')
    if setting.effort:
        lines.append(f'effort = "{setting.effort}"')
    lines.append(f"timeout_minutes = {setting.timeout_minutes}")
    return _write(role, "\n".join(lines), project)


def reset_role(role: str, project: Path | None) -> Path:
    """Retire le bloc [roles.<rôle>] ; le rôle retombe sur le niveau inférieur."""
    roles.validate(role, "claude-code", None, None, None)
    return _write(role, "", project)


def fingerprint(project: Path) -> str:
    """Empreinte des deux fichiers de configuration, pour l'instantané."""
    texts = []
    for path in (_factory_file(), _project_file(project)):
        if not path.exists() and not path.is_symlink():
            texts.append("-")
            continue
        text = safe_io.read_text_safe(path)
        # « absent » (-) et « non lisible » (!) ont des empreintes différentes
        texts.append("!" if text is None else "f:" + text)
    return hashlib.sha256("\n--\n".join(texts).encode()).hexdigest()
