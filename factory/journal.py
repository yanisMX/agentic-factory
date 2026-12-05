"""Journal du projet (docs/journal.md) : une ligne par événement, en ajout seul.

Une ligne ne recopie jamais de détail (raison de refus, sortie de make check) : elle
pointe vers le commit ou la revue. Ainsi le journal ne peut pas faire fuir de secret.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from factory import gitops

JOURNAL = gitops.JOURNAL
_HEADER = (
    "# Journal du projet\n\nFormat : date heure | outil/modèle | ticket | phase | action | état\n\n"
)
UNKNOWN = "inconnu"


def who(tool: str | None = None, model: str | None = None) -> str:
    """Outil et modèle : option de la CLI, sinon variable d'environnement, sinon inconnu."""
    tool = tool or os.environ.get("FACTORY_TOOL") or UNKNOWN
    model = model or os.environ.get("FACTORY_MODEL") or UNKNOWN
    return f"{tool}/{model}"


def append(
    project: Path,
    ticket: str,
    phase: str,
    action: str,
    state: str,
    tool: str | None = None,
    model: str | None = None,
) -> Path:
    path = project / JOURNAL
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    author = who(tool, model)
    if author == f"{UNKNOWN}/{UNKNOWN}":
        author = _lock_holder(project) or author
    fields = (_field(f) for f in (author, ticket, phase, action, state))
    line = f"- {stamp} | {' | '.join(fields)}\n"
    with path.open("a", encoding="utf-8") as handle:
        if handle.tell() == 0:
            handle.write(_HEADER)
        handle.write(line)
    return path


def _field(value: str) -> str:
    """Un champ tient sur une ligne et ne contient pas de séparateur."""
    return " ".join(value.replace("|", "/").split())


def _lock_holder(project: Path) -> str | None:
    """Détenteur du verrou du projet (ticket 06), à défaut d'outil et de modèle donnés."""
    try:
        path = gitops.git_dir(project) / "factory" / "lock.json"
    except gitops.GitError:  # pas un dépôt git
        return None
    if not path.exists():
        return None
    holder = json.loads(path.read_text(encoding="utf-8")).get("holder")
    return holder if isinstance(holder, str) else None


def append_only_violations(project: Path) -> list[str]:
    """Le journal de HEAD doit rester le début du journal courant."""
    before = gitops.show_head(project, JOURNAL)
    if before is None:
        return []
    path = project / JOURNAL
    now = path.read_text(encoding="utf-8") if path.exists() else ""
    if now.startswith(before):
        return []
    return [f"{JOURNAL} : le journal est en ajout seul, une ligne existante a changé"]


def append_block(project: Path, text: str) -> Path:
    """Ajoute un bloc libre (synthèse de fin de fonctionnalité) à la fin du journal."""
    path = project / JOURNAL
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        if handle.tell() == 0:
            handle.write(_HEADER)
        handle.write(f"\n{text.rstrip()}\n\n")
    return path


def feature_minutes(project: Path, feature: str) -> int | None:
    """Minutes depuis la première ligne de la fonctionnalité au journal."""
    path = project / JOURNAL
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = [p.strip() for p in line[2:].split("|")] if line.startswith("- ") else []
        if len(parts) >= 3 and parts[2].startswith(f"{feature}/"):
            try:
                start = datetime.strptime(parts[0], "%Y-%m-%d %H:%M")
            except ValueError:
                continue
            return int((datetime.now() - start).total_seconds() // 60)
    return None


def feature_notes(project: Path, feature: str) -> int:
    path = project / JOURNAL
    if not path.exists():
        return 0
    return sum(
        1
        for line in path.read_text(encoding="utf-8").splitlines()
        if f"| {feature}/" in line and "| note : " in line
    )


VALIDATION = "validation : "
DEPLOYMENT = "déploiement : "


def _events(project: Path, feature: str) -> list[tuple[datetime, str]]:
    path = project / JOURNAL
    if not path.exists():
        return []
    found = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = [p.strip() for p in line[2:].split("|")] if line.startswith("- ") else []
        if len(parts) >= 5 and parts[2].startswith(f"{feature}/"):
            try:
                found.append((datetime.strptime(parts[0], "%Y-%m-%d %H:%M"), parts[4]))
            except ValueError:
                continue
    return found


def has_validation(project: Path, feature: str) -> bool:
    return any(action.startswith(VALIDATION) for _, action in _events(project, feature))


def yes_to_deploy_minutes(project: Path, feature: str) -> int | None:
    """Minutes du 1er « oui » sur la maquette au 1er déploiement qui le suit ; None sinon."""
    events = _events(project, feature)
    yes = next((when for when, action in events if action.startswith(VALIDATION)), None)
    if yes is None:
        return None
    deploy = next(
        (when for when, action in events if action.startswith(DEPLOYMENT) and when >= yes), None
    )
    return None if deploy is None else int((deploy - yes).total_seconds() // 60)
