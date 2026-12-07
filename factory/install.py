"""Installation de l'usine dans ~/.claude : liens élément par élément, sauvegarde, lanceur.

Jamais touchés : skills/synced, projects, settings.json et les identifiants.
Sous FACTORY_TESTING, refuse de viser le vrai dossier personnel.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath

from factory.snapshot import DEFAULT_FACTORY_ROOT

PROTECTED = (
    "skills/synced",
    "projects",
    "settings.json",
    "settings.local.json",
    ".credentials.json",
    "credentials.json",
)
LAUNCHER = "agentic-factory-bin/factory-hook"
# lanceur → module Python exécuté
LAUNCHERS = {LAUNCHER: "factory.hook", "agentic-factory-bin/factory": "factory"}
BACKUP_DIR = "agentic-factory-backup"


class InstallRefused(Exception):
    """Installation refusée (cible protégée ou vrai dossier personnel en test)."""


@dataclass(frozen=True)
class Action:
    kind: str  # link, backup, unchanged, launcher, skipped, unlink
    target: Path
    source: Path | None = None


@dataclass(frozen=True)
class InstallReport:
    actions: list[Action] = field(default_factory=list)


def install(
    home: Path,
    repo: Path | None = None,
    dry_run: bool = False,
    now: datetime | None = None,
    python: str | None = None,
) -> InstallReport:
    home = home.expanduser()
    if os.environ.get("FACTORY_TESTING") and home.resolve() == Path.home().resolve():
        raise InstallRefused(
            "FACTORY_TESTING est défini : refus de viser le vrai dossier personnel "
            f"({home}) ; passer --home vers un dossier factice"
        )
    repo = (repo or DEFAULT_FACTORY_ROOT).resolve()
    claude = home / ".claude"
    backup = _Backup(claude / BACKUP_DIR, (now or datetime.now()).strftime("%Y%m%d-%H%M%S"))
    report = InstallReport()

    for rel, source in plan(repo):
        target = claude / rel
        if is_protected(rel):
            report.actions.append(Action("skipped", target, source))
            continue
        if target.is_symlink() and target.resolve() == source.resolve():
            report.actions.append(Action("unchanged", target, source))
            continue
        if target.exists() or target.is_symlink():
            report.actions.append(Action("backup", target, backup.path_for(rel)))
            if not dry_run:
                backup.move(target, rel)
        report.actions.append(Action("link", target, source))
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(source)

    report.actions.extend(_stale_agent_links(claude, repo, dry_run))
    for rel, module in LAUNCHERS.items():
        report.actions.extend(
            _launcher(claude, rel, module, repo, python or sys.executable, backup, dry_run)
        )
    return report


def plan(repo: Path) -> list[tuple[str, Path]]:
    """(chemin relatif dans ~/.claude, source dans le dépôt) de chaque lien."""
    links: list[tuple[str, Path]] = [("agentic-factory", repo)]
    agents = repo / "agents"
    if agents.is_dir():
        links += [(f"agents/{a.name}", a) for a in sorted(agents.glob("*.md"))]
    skills = repo / "skills"
    if skills.is_dir():
        links += [(f"skills/{s.name}", s) for s in sorted(skills.iterdir()) if s.is_dir()]
    if (repo / "pipeline").is_dir():
        links.append(("skills/pipeline", repo / "pipeline"))
    return links


def _stale_agent_links(claude: Path, repo: Path, dry_run: bool) -> list[Action]:
    """Liens de ~/.claude/agents vers un agent que l'usine ne fournit plus (agent supprimé).

    Seuls les liens qui visent le dossier agents/ de l'usine sont retirés : un agent
    personnel, ou un lien vers ailleurs, n'est jamais touché.
    """
    agents = claude / "agents"
    if not agents.is_dir():
        return []
    ours = (repo / "agents").resolve()
    actions = []
    for link in sorted(agents.glob("*.md")):
        if not link.is_symlink():
            continue
        target = Path(os.readlink(link))
        target = target if target.is_absolute() else link.parent / target
        if target.parent.resolve() != ours or target.exists():
            continue
        actions.append(Action("unlink", link, target))
        if not dry_run:
            link.unlink()
    return actions


def is_protected(rel: str) -> bool:
    parts = PurePosixPath(rel).parts
    for protected in PROTECTED:
        p = PurePosixPath(protected).parts
        if parts[: len(p)] == p or p[: len(parts)] == parts:
            return True
    return False


def launcher_text(repo: Path, python: str, module: str = "factory.hook") -> str:
    return (
        "#!/bin/sh\n"
        "# Généré par factory install : ne pas modifier à la main.\n"
        f'PYTHONPATH="{repo}${{PYTHONPATH:+:$PYTHONPATH}}"\n'
        "export PYTHONPATH\n"
        # -P : jamais le dossier courant en tête des imports ; sinon, lancé depuis le
        # dépôt de l'usine en cours de modification, le lanceur importerait ce code-là.
        f'exec "{python}" -P -m {module} "$@"\n'
    )


def _launcher(
    claude: Path,
    rel: str,
    module: str,
    repo: Path,
    python: str,
    backup: _Backup,
    dry_run: bool,
) -> list[Action]:
    target = claude / rel
    text = launcher_text(repo, python, module)
    if target.is_file() and not target.is_symlink() and target.read_text() == text:
        return [Action("unchanged", target)]
    actions = []
    if target.exists() or target.is_symlink():
        actions.append(Action("backup", target, backup.path_for(rel)))
        if not dry_run:
            backup.move(target, rel)
    actions.append(Action("launcher", target))
    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
        target.chmod(0o755)
    return actions


class _Backup:
    """Dossier de sauvegarde horodaté, créé seulement s'il sert."""

    def __init__(self, root: Path, stamp: str) -> None:
        self.root = root
        self.stamp = stamp
        self._dir: Path | None = None

    def _directory(self) -> Path:
        if self._dir is None:
            candidate, n = self.root / self.stamp, 1
            while candidate.exists():
                candidate, n = self.root / f"{self.stamp}-{n}", n + 1
            self._dir = candidate
        return self._dir

    def path_for(self, rel: str) -> Path:
        return (self._dir or self.root / self.stamp) / rel

    def move(self, target: Path, rel: str) -> None:
        dest = self._directory() / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        target.rename(dest)
