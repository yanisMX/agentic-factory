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
    project: Path,
    feature: str,
    ticket: str,
    head: str | None,
    delegated_n: int | None,
    delegated_status: str | None,
) -> Pending | None:
    """Lit puis supprime le passage en attente ; le statut vient de l'instantané protégé.

    None sans délégation notée (`delegated_n`). Sinon le statut est `delegated_status`, ou
    `error` s'il manque (passage interrompu) ; le fichier ne donne que l'usage, et seulement
    s'il porte le `head` et le `n` attendus. Un dossier à la place du fichier : interrompu.
    """
    try:
        path = _path(project, feature, ticket)
    except ValueError:  # nom hors motif : rien à lire, rien à supprimer
        return None
    if path.parent.is_symlink():  # l'agent a redirigé le dossier : rien à lire ni à supprimer
        if delegated_n is None:
            return None
        return Pending(_status(delegated_status), "inconnu", None, None)
    data = safe_io.read_json_safe(path)
    try:
        path.unlink(missing_ok=True)
    except OSError:  # dossier : IsADirectoryError, ou PermissionError sous macOS
        return None if delegated_n is None else Pending("error", "inconnu", None, None)
    if delegated_n is None:
        return None
    status = _status(delegated_status)
    if not isinstance(data, dict) or head is None or data.get("head") != head:
        return Pending(status, "inconnu", None, None)
    if type(data.get("n")) is not int or data["n"] != delegated_n:
        return Pending(status, "inconnu", None, None)
    tool = data.get("tool")
    if not isinstance(tool, str) or not valid_tool(tool):
        tool = "inconnu"
    return Pending(status, tool, _count(data.get("tokens")), _count(data.get("duration_ms")))


def _status(delegated_status: str | None) -> str:
    return delegated_status if delegated_status in STATUSES else "error"


def valid_tool(tool: str) -> bool:
    return _TOOL.fullmatch(tool) is not None
