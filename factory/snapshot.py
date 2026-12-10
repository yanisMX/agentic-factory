"""Instantané pris par next avant le passage d'un agent, comparé par les garde-fous."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from factory import gitops, roles_store, safe_io

DEFAULT_FACTORY_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Snapshot:
    feature: str
    ticket: str
    agent: str
    head: str
    branch: str
    stash: str
    git_meta: str
    factory_commit: str | None
    roles_config: str | None = (
        None  # empreinte de la table des rôles (C2) ; None = ancien instantané
    )
    cli_config: str | None = None  # empreinte de .codex/ et .agents/ (C6)
    delegated_n: int | None = None  # n du passage lancé par `factory delegate` (C12)
    delegated_status: str | None = None  # statut écrit par `finish` : absent = interrompu


def _path(project: Path) -> Path:
    return gitops.git_dir(project) / "factory" / "snapshot.json"


def factory_commit(factory_root: Path) -> str | None:
    return gitops.head(factory_root) if gitops.is_repo(factory_root) else None


def take(project: Path, feature: str, ticket: str, agent: str, factory_root: Path) -> Snapshot:
    previous = load(project)
    # Un changement fait pendant un passage refusé reste refusé (C2, C6) : même ticket,
    # même référence ; l'utilisateur change la table entre deux tickets.
    same = previous is not None and (previous.feature, previous.ticket) == (feature, ticket)
    snap = Snapshot(
        feature=feature,
        ticket=ticket,
        agent=agent,
        head=gitops.head(project),
        branch=gitops.branch(project),
        stash=gitops.stash_fingerprint(project),
        git_meta=previous.git_meta if previous and same else gitops.meta_fingerprint(project),
        factory_commit=factory_commit(factory_root),
        roles_config=(
            previous.roles_config if previous and same else roles_store.fingerprint(project)
        ),
        cli_config=(
            previous.cli_config if previous and same else gitops.cli_config_fingerprint(project)
        ),
    )
    safe_io.write_text_atomic(_path(project), json.dumps(asdict(snap)))
    return snap


def drifted(project: Path, snap: Snapshot) -> list[str]:
    """Références (table des rôles, configuration des CLI, Git) qui ont changé depuis `snap`."""
    reasons = []
    if snap.roles_config is not None and roles_store.fingerprint(project) != snap.roles_config:
        reasons.append("la table des rôles (config.toml)")
    if snap.cli_config is not None and gitops.cli_config_fingerprint(project) != snap.cli_config:
        reasons.append("la configuration des CLI (" + ", ".join(gitops.CLI_DIRS) + ")")
    if gitops.meta_fingerprint(project) != snap.git_meta:
        reasons.append("la configuration locale de Git")
    return reasons


def load(project: Path) -> Snapshot | None:
    path = _path(project)
    if not path.exists():
        return None
    return Snapshot(**json.loads(path.read_text()))


def mark_delegated(project: Path, n: int) -> None:
    """Note, avec l'instantané protégé, qu'un passage délégué numéro `n` est lancé."""
    snap = load(project)
    if snap is not None:
        safe_io.write_text_atomic(
            _path(project), json.dumps(asdict(replace(snap, delegated_n=n, delegated_status=None)))
        )


def mark_status(project: Path, status: str) -> None:
    """Note le statut du passage délégué : seul `finish` l'écrit, l'agent n'y touche pas."""
    snap = load(project)
    if snap is not None:
        safe_io.write_text_atomic(
            _path(project), json.dumps(asdict(replace(snap, delegated_status=status)))
        )


def _quota_path(project: Path) -> Path:
    return gitops.git_dir(project) / "factory" / "quota_refusals.json"


def quota_refusals(project: Path, key: str) -> int:
    """Refus « quota » sans tentative du ticket `key` (`feature/ticket`) ; survit à `next`."""
    data = safe_io.read_json_safe(_quota_path(project))
    value = data.get(key, 0) if isinstance(data, dict) else 0
    return value if isinstance(value, int) else 0


def set_quota_refusals(project: Path, key: str, count: int) -> None:
    data = safe_io.read_json_safe(_quota_path(project))
    data = dict(data) if isinstance(data, dict) else {}
    if data.get(key, 0) != count:
        data[key] = count
        safe_io.write_text_atomic(_quota_path(project), json.dumps(data))
