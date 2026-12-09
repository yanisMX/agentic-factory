"""Passage délégué en attente : .factory/delegate/pending/<feature>-<ticket>.json (ticket 08).

Écrit par `delegate.finish`, lu puis supprimé par `advance`. Le dossier est modifiable par
l'agent : lecture par `safe_io`, champs revalidés, lien au HEAD de l'instantané.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from factory import safe_io

STATUSES = ("ok", "quota", "timeout", "error")
_TOOL = re.compile(r"[A-Za-z0-9._-]{1,40}")
_SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}")  # ni `/` ni `.` : pas de `..`
_NUM = re.compile(r"[0-9]{2,3}|mockup|final")


@dataclass(frozen=True)
class Pending:
    status: str
    tool: str
    tokens: int | None
    duration_ms: int | None


def _path(project: Path, feature: str, ticket: str) -> Path:
    if not _SLUG.fullmatch(feature) or not _NUM.fullmatch(ticket):
        raise ValueError(f"fonctionnalité ou ticket invalide : {feature!r} {ticket!r}")
    return project / ".factory" / "delegate" / "pending" / f"{feature}-{ticket}.json"


def write(project: Path, feature: str, ticket: str, head: str, data: dict[str, object]) -> None:
    safe_io.write_text_atomic(
        _path(project, feature, ticket), json.dumps({"head": head, **data}, indent=2)
    )


def _count(value: object) -> int | None:
    return value if type(value) is int and value >= 0 else None


def take(
    project: Path, feature: str, ticket: str, head: str | None, delegated_n: int | None
) -> Pending | None:
    """Lit puis supprime le passage en attente.

    None s'il manque, diffère de `head`, ne porte pas le `n` de la délégation notée par
    l'instantané, ou est faux. Un dossier à la place du fichier est un passage interrompu.
    """
    try:
        path = _path(project, feature, ticket)
    except ValueError:  # nom hors motif : rien à lire, rien à supprimer
        return None
    data = safe_io.read_json_safe(path)
    try:
        path.unlink(missing_ok=True)
    except OSError:  # dossier : IsADirectoryError, ou PermissionError sous macOS
        return Pending("error", "inconnu", None, None)
    if not isinstance(data, dict) or head is None or data.get("head") != head:
        return None
    if delegated_n is None or type(data.get("n")) is not int or data["n"] != delegated_n:
        return None
    status, tool = data.get("status"), data.get("tool")
    if status not in STATUSES or not isinstance(tool, str) or not valid_tool(tool):
        return None
    return Pending(status, tool, _count(data.get("tokens")), _count(data.get("duration_ms")))


def valid_tool(tool: str) -> bool:
    return _TOOL.fullmatch(tool) is not None
