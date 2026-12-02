"""Lecture des fichiers ticket d'une fonctionnalité."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_TITLE = re.compile(r"^#\s*(\d+)\s*:\s*(.+)$", re.M)


class TicketFormatError(Exception):
    """Fichier ticket mal formé."""


@dataclass(frozen=True)
class Ticket:
    num: str
    title: str
    status: str
    blocked_by: tuple[str, ...]
    security_boundary: bool
    path: Path
    kind: str = "feature"


def _field(text: str, name: str, path: Path, default: str | None = None) -> str:
    match = re.search(rf"^{re.escape(name)}:\s*(.*?)\s*$", text, re.M)
    if match:
        return match.group(1)
    if default is None:
        raise TicketFormatError(f"{path.name} : champ « {name} » absent")
    return default


def parse_ticket(path: Path) -> Ticket:
    text = path.read_text(encoding="utf-8")
    title = _TITLE.search(text)
    if not title:
        raise TicketFormatError(f"{path.name} : titre « # NN: titre » absent")
    blocked = _field(text, "Blocked by", path, "None")
    return Ticket(
        num=title.group(1),
        title=title.group(2).strip(),
        status=_field(text, "Status", path),
        blocked_by=tuple(b.strip() for b in blocked.split(",") if b.strip() not in ("", "None")),
        security_boundary=_field(text, "Security boundary", path, "no").lower() == "yes",
        path=path,
        kind=_field(text, "Kind", path, "feature").lower(),
    )


PROFILES = ("full", "light")


def feature_profile(feature_dir: Path) -> str:
    """Profil de la fonctionnalité, lu dans la ligne `Profile:` de spec.md (défaut : full)."""
    spec = feature_dir / "spec.md"
    text = spec.read_text(encoding="utf-8") if spec.exists() else ""
    profile = _field(text, "Profile", spec, "full").lower()
    if profile not in PROFILES:
        raise TicketFormatError(
            f"spec.md : Profile « {profile} » inconnu (valeurs permises : {', '.join(PROFILES)})"
        )
    return profile


def load_tickets(feature_dir: Path) -> list[Ticket]:
    files = sorted((feature_dir / "tickets").glob("*.md"))
    return sorted((parse_ticket(f) for f in files), key=lambda t: t.num)


def set_status(path: Path, status: str) -> None:
    text = path.read_text(encoding="utf-8")
    new, count = re.subn(r"^Status:.*$", f"Status: {status}", text, count=1, flags=re.M)
    if count != 1:
        raise TicketFormatError(f"{path.name} : ligne Status absente")
    path.write_text(new, encoding="utf-8")
