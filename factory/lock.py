"""Verrou du projet (v2, ticket 06) : un seul orchestrateur travaille à la fois.

Le verrou vit hors de git, dans `.git/factory/lock.json` : détenteur (outil/modèle),
heure de prise et heure de la dernière activité. Chaque commande de l'usine renouvelle
l'activité ; sans activité pendant 30 minutes, le verrou expire.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from pathlib import Path

from factory import gitops, journal

EXPIRY = timedelta(minutes=30)


class LockHeld(Exception):
    """Un autre orchestrateur tient le verrou, et il est actif."""


ANONYMOUS = f"{journal.UNKNOWN}/{journal.UNKNOWN}"


@dataclass(frozen=True)
class Lock:
    holder: str
    since: datetime
    activity: datetime
    delegation: dict[str, str] | None = None  # passage délégué en cours (ticket 06)

    def deadline(self) -> datetime | None:
        value = (self.delegation or {}).get("deadline")
        return datetime.fromisoformat(value) if value else None

    def active(self, now: datetime) -> bool:
        deadline = self.deadline()
        # un passage de 60 minutes ne laisse pas expirer un verrou de 30 minutes
        return now - self.activity < EXPIRY or (deadline is not None and now < deadline)


def _path(project: Path) -> Path:
    return gitops.git_dir(project) / "factory" / "lock.json"


def read(project: Path) -> Lock | None:
    path = _path(project)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("verrou mal formé : objet JSON attendu")
    delegation = data.get("delegation")
    try:
        return Lock(
            holder=str(data["holder"]),
            since=datetime.fromisoformat(data["since"]),
            activity=datetime.fromisoformat(data["activity"]),
            delegation={str(k): str(v) for k, v in delegation.items()}
            if isinstance(delegation, dict)
            else None,
        )
    except TypeError as exc:  # une date qui n'est pas un texte
        raise ValueError(f"verrou mal formé : {exc}") from exc


def _write(project: Path, lock: Lock) -> None:
    path = _path(project)
    path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, object] = {
        "holder": lock.holder,
        "since": lock.since.isoformat(),
        "activity": lock.activity.isoformat(),
    }
    if lock.delegation:
        data["delegation"] = lock.delegation
    path.write_text(json.dumps(data) + "\n", encoding="utf-8")


def claim(
    project: Path, tool: str | None = None, model: str | None = None, force: bool = False
) -> Lock:
    """Prend le verrou. Refuse si un autre le tient et qu'il est actif, sauf force."""
    now = datetime.now()
    holder = journal.who(tool, model)
    if journal.UNKNOWN in holder.split("/"):
        raise LockHeld("claim exige --tool et --model (ou FACTORY_TOOL et FACTORY_MODEL)")
    current = read(project)
    if current is not None and current.holder != holder and current.active(now):
        if not force:
            raise LockHeld(
                f"verrou tenu par {current.holder}, actif à "
                f"{current.activity:%H:%M} ; il expire après 30 min sans activité"
            )
        journal.append(
            project, "-/-", "-", f"claim --force : verrou repris à {current.holder}", "-",
            tool, model,
        )  # fmt: skip
    since = current.since if current is not None and current.holder == holder else now
    lock = Lock(holder, since, now)
    _write(project, lock)
    return lock


def touch(project: Path, tool: str | None = None, model: str | None = None) -> None:
    """Renouvelle l'activité du verrou. Refuse un autre orchestrateur identifié s'il est actif.

    Une commande sans identité est celle du détenteur (claim donne l'identité une fois) :
    le verrou coordonne des orchestrateurs qui suivent les consignes, il ne les authentifie pas.
    """
    current = read(project)
    if current is None:
        return
    caller = journal.who(tool, model)
    now = datetime.now()
    if caller != ANONYMOUS and caller != current.holder and current.active(now):
        raise LockHeld(
            f"verrou tenu par {current.holder}, actif à {current.activity:%H:%M} : "
            f"{caller} doit attendre son expiration ou faire factory claim --force"
        )
    _write(project, replace(current, activity=now))


def set_delegation(
    project: Path, role: str, tool: str, model: str | None, deadline: datetime
) -> None:
    """Note le passage délégué en cours ; sans verrou pris, il n'y a rien à noter."""
    current = read(project)
    if current is not None:
        delegation = {
            "role": role,
            "tool": tool,
            "model": model or "défaut",
            "deadline": deadline.isoformat(),
        }
        _write(project, replace(current, delegation=delegation))


def clear_delegation(project: Path) -> None:
    current = read(project)
    if current is not None and current.delegation is not None:
        _write(project, replace(current, delegation=None))


def describe(project: Path) -> str:
    current = read(project)
    if current is None:
        return "Verrou : libre"
    state = "actif" if current.active(datetime.now()) else "expiré"
    text = (
        f"Verrou : {current.holder}, pris à {current.since:%Y-%m-%d %H:%M}, "
        f"dernière activité {current.activity:%H:%M} ({state})"
    )
    deadline = current.deadline()
    if current.delegation and deadline is not None:
        d = current.delegation
        text += (
            f" ; passage en cours : {d.get('role')} par {d.get('tool')}/{d.get('model')}, "
            f"jusqu'à {deadline:%H:%M}"
        )
    return text
