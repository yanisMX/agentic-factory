"""Table des rôles, pure : quel outil, quel modèle, quel effort tiennent chaque rôle.

Reçoit des documents TOML déjà lus (des dict), jamais un chemin. Contenu au ticket 03.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import TypeAlias

from factory.machine import ROLES

TOOLS: tuple[str, ...] = ("claude-code", "codex", "agy")
DEFAULT_TIMEOUT_MINUTES = 60
MAX_TIMEOUT_MINUTES = 1440  # 24 h : borne de la menace C13
_SAFE = re.compile(r"[A-Za-z0-9._:/][A-Za-z0-9._:/-]{0,99}")  # jamais un tiret en tête : option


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
    table: dict[str, RoleSetting] = {}
    for role in ROLES:
        table[role] = RoleSetting("claude-code", None, None, DEFAULT_TIMEOUT_MINUTES, "défaut")
        for source, doc in (("usine", factory_doc), ("projet", project_doc)):
            section = _section(doc, role)
            if section is not None:
                setting = RoleSetting(
                    str(section.get("tool", "claude-code")),
                    _text(section.get("model")),
                    _text(section.get("effort")),
                    section.get("timeout_minutes", DEFAULT_TIMEOUT_MINUTES),  # type: ignore[arg-type]
                    source,
                )
                if not isinstance(setting.timeout_minutes, int) or isinstance(
                    setting.timeout_minutes, bool
                ):
                    raise RoleError(f"[roles.{role}] ({source}) : durée illisible")
                try:
                    validate(
                        role, setting.tool, setting.model, setting.effort, setting.timeout_minutes
                    )
                except RoleError as exc:
                    raise RoleError(f"[roles.{role}] ({source}) : {exc}") from exc
                table[role] = setting
    return table


def _section(doc: Mapping[str, object], role: str) -> Mapping[str, object] | None:
    roles = doc.get("roles")
    section = roles.get(role) if isinstance(roles, Mapping) else None
    return section if isinstance(section, Mapping) else None


def _text(value: object) -> str | None:
    if value is not None and not isinstance(value, str):
        raise RoleError(f"valeur refusée : {value!r} n'est pas un texte")
    return value or None


def validate(
    role: str, tool: str, model: str | None, effort: str | None, timeout_minutes: int | None
) -> None:
    """Lève RoleError si le réglage est refusé."""
    from factory.tools import EFFORTS  # import tardif : factory.tools importe ce module

    if role not in ROLES:
        raise RoleError(f"rôle inconnu : {role} (admis : {', '.join(ROLES)})")
    if tool not in TOOLS:
        raise RoleError(f"outil inconnu : {tool} (admis : {', '.join(TOOLS)})")
    for name, value in (("modèle", model), ("effort", effort)):
        if value is not None and not _SAFE.fullmatch(value):
            raise RoleError(
                f"{name} refusé : 1 à 100 caractères parmi A-Za-z0-9._:/-, sans tiret en tête"
            )
    if effort is not None and effort not in EFFORTS[tool]:
        raise RoleError(
            f"effort {effort} non admis pour {tool} (admis : {', '.join(EFFORTS[tool])})"
        )
    if timeout_minutes is not None and timeout_minutes <= 0:
        raise RoleError("la durée doit être supérieure à 0 minute")
    if timeout_minutes is not None and timeout_minutes > MAX_TIMEOUT_MINUTES:
        raise RoleError(f"la durée ne peut pas dépasser {MAX_TIMEOUT_MINUTES} minutes")


def effective(
    table: RoleTable, role: str, tool: str | None = None, model: str | None = None
) -> RoleSetting:
    """Réglage d'un seul passage, avec la substitution --tool / --model."""
    base = table[role]
    if tool is None or tool == base.tool:
        return replace(base, model=model or base.model)
    return replace(base, tool=tool, model=model, effort=None)  # modèle et effort suivent l'outil


def is_delegated(setting: RoleSetting) -> bool:
    """Vrai si le rôle n'est pas tenu par claude-code."""
    return setting.tool != "claude-code"
