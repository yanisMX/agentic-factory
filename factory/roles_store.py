"""Adaptateur fichiers de la table des rôles : config.toml de l'usine et du projet (ticket 03)."""

from __future__ import annotations

import hashlib
import re
import tomllib
from pathlib import Path

from factory import roles, vault
from factory.roles import RoleSetting, RoleTable


def _factory_file() -> Path:
    return vault.config_dir() / "config.toml"


def _project_file(project: Path) -> Path:
    return project / ".factory" / "config.toml"


def _read(path: Path) -> dict[str, object]:
    return tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def load(project: Path | None) -> RoleTable:
    """Table résolue : usine, puis surcharge de <projet>/.factory/config.toml."""
    project_doc = _read(_project_file(project)) if project is not None else {}
    return roles.resolve(_read(_factory_file()), project_doc)


def _without_block(text: str, role: str) -> str:
    out: list[str] = []
    skipping = False
    for line in text.splitlines():
        if re.match(r"^\s*\[", line):
            skipping = re.fullmatch(rf"\s*\[roles\.{re.escape(role)}\]\s*", line) is not None
        if not skipping:
            out.append(line)
    return "\n".join(out).rstrip("\n")


def _write(role: str, block: str, project: Path | None) -> Path:
    path = _project_file(project) if project is not None else _factory_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = _without_block(path.read_text(encoding="utf-8") if path.exists() else "", role)
    parts = [p for p in (kept, block.rstrip("\n")) if p]
    path.write_text("\n\n".join(parts) + "\n" if parts else "", encoding="utf-8")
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
    digest = hashlib.sha256()
    for path in (_factory_file(), _project_file(project)):
        digest.update(path.read_bytes() if path.is_file() else b"-")
    return digest.hexdigest()
