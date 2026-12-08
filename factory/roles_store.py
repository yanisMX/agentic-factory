"""Adaptateur fichiers de la table des rôles : config.toml de l'usine et du projet (ticket 03)."""

from __future__ import annotations

from pathlib import Path

from factory.roles import RoleSetting, RoleTable


def load(project: Path | None) -> RoleTable:
    """Table résolue : usine, puis surcharge de <projet>/.factory/config.toml."""
    raise NotImplementedError


def set_role(role: str, setting: RoleSetting, project: Path | None) -> Path:
    """Remplace le seul bloc [roles.<rôle>] ; rend le chemin écrit."""
    raise NotImplementedError


def fingerprint(project: Path) -> str:
    """Empreinte des deux fichiers de configuration, pour l'instantané."""
    raise NotImplementedError
