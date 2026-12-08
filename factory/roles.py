"""Table des rôles, pure : quel outil, quel modèle, quel effort tiennent chaque rôle.

Reçoit des documents TOML déjà lus (des dict), jamais un chemin. Contenu au ticket 03.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TypeAlias

TOOLS: tuple[str, ...] = ("claude-code", "codex", "agy")
DEFAULT_TIMEOUT_MINUTES = 60


@dataclass(frozen=True)
class RoleSetting:
    tool: str  # dans TOOLS
    model: str | None  # None = défaut de l'outil (ou du frontmatter pour claude-code)
    effort: str | None  # None = défaut de l'outil
    timeout_minutes: int  # > 0
    source: str  # "défaut" | "usine" | "projet"


RoleTable: TypeAlias = Mapping[str, RoleSetting]  # une entrée par rôle de machine.ROLES


class RoleError(Exception):
    """Rôle, outil, modèle, effort ou durée refusé."""


def resolve(factory_doc: Mapping[str, object], project_doc: Mapping[str, object]) -> RoleTable:
    """Table en vigueur : une section du projet remplace toute l'entrée de l'usine."""
    raise NotImplementedError


def validate(
    role: str, tool: str, model: str | None, effort: str | None, timeout_minutes: int | None
) -> None:
    """Lève RoleError si le réglage est refusé."""
    raise NotImplementedError


def effective(
    table: RoleTable, role: str, tool: str | None = None, model: str | None = None
) -> RoleSetting:
    """Réglage d'un seul passage, avec la substitution --tool / --model."""
    raise NotImplementedError


def is_delegated(setting: RoleSetting) -> bool:
    """Vrai si le rôle n'est pas tenu par claude-code."""
    raise NotImplementedError
