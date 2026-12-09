"""Conversations des passages délégués : .factory/delegate/conversations.json (ticket 07)."""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

from factory import tools

_RESUME_AFTER = re.compile(r"red|tests-fix-\d+|attempt-\d+")


@dataclass(frozen=True)
class Conversation:
    tool: str
    conversation_id: str
    phase: str  # phase du passage qui l'a ouverte ou reprise
    tokens: int | None = None  # total cumulé du fil (Codex) ; ticket 08 en soustrait le passage


def should_resume(
    phase: str, last_factory_phase: str | None, stored: Conversation | None, tool: str
) -> bool:
    """Pure : reprendre seulement en phase code, après red, tests-fix-<n> ou attempt-<n>."""
    return (
        phase == "code"
        and last_factory_phase is not None
        and _RESUME_AFTER.fullmatch(last_factory_phase) is not None
        and stored is not None
        and stored.tool == tool
        and tool in tools.ADAPTERS
        and tools.ADAPTERS[tool].valid_conversation_id(stored.conversation_id)
    )


def _path(project: Path) -> Path:
    return project / ".factory" / "delegate" / "conversations.json"


def _read(project: Path) -> dict[str, object]:
    path = _path(project)
    if path.is_symlink():  # lien posé par l'agent : pas de conversation, on ne le suit pas
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # fichier modifiable par l'agent : illisible = vide
        return {}
    return data if isinstance(data, dict) else {}


def load(project: Path, feature: str, ticket: str, role: str) -> Conversation | None:
    entry = _read(project).get(f"{feature}/{ticket}/{role}")
    if not isinstance(entry, dict):
        return None
    tool, conv_id, phase, tokens = (
        entry.get(k) for k in ("tool", "conversation_id", "phase", "tokens")
    )
    if not (isinstance(tool, str) and isinstance(conv_id, str) and isinstance(phase, str)):
        return None
    return Conversation(tool, conv_id, phase, tokens if type(tokens) is int else None)


def _write(project: Path, data: dict[str, object]) -> None:
    path = _path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    # mkstemp : nom aléatoire, création exclusive, sans suivre un lien posé à l'avance
    fd, name = tempfile.mkstemp(dir=path.parent, prefix="conversations.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(data, indent=2))
        os.replace(name, path)  # remplace un lien sans le suivre
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def save(project: Path, feature: str, ticket: str, role: str, conv: Conversation) -> None:
    data = _read(project)
    data[f"{feature}/{ticket}/{role}"] = asdict(conv)
    _write(project, data)


def remove(project: Path, feature: str, ticket: str, role: str) -> None:
    data = _read(project)
    if data.pop(f"{feature}/{ticket}/{role}", None) is not None:
        _write(project, data)
