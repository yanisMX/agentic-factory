"""Installation de l'usine dans ~/.claude : liens élément par élément, sauvegarde, lanceur.

Jamais touchés : skills/synced, projects, settings.json et les identifiants.
Sous FACTORY_TESTING, refuse de viser le vrai dossier personnel.
"""

from __future__ import annotations

import json
import os
import shlex
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath

from factory import gitops, vendor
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
# Skills et hook de Codex (`$CODEX_HOME` ou ~/.codex) et d'agy, posés si leur dossier existe.
# Jamais touchés (menace C19) : auth.json, config.toml, réglages et jetons
# d'agy, `~/.agents/skills`. Seuls les dossiers de skills et les deux `hooks.json` (créés
# s'ils manquent) sont écrits.


class InstallRefused(Exception):
    """Installation refusée (cible protégée ou vrai dossier personnel en test)."""


@dataclass(frozen=True)
class Action:
    kind: str  # link, backup, unchanged, launcher, skipped, unlink, hook, hint, vendor
    target: Path
    source: Path | None = None


@dataclass(frozen=True)
class InstallReport:
    actions: list[Action] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # à afficher : blocs et marche à suivre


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

    links = plan(repo) + _vendored(repo, claude, dry_run, report)
    for rel, source in links:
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

    skills = [(rel, src) for rel, src in links if rel.startswith("skills/")]
    _install_tools(home, skills, claude, backup, dry_run, python or sys.executable, report)
    report.actions.extend(_stale_agent_links(claude, repo, dry_run))
    for rel, module in LAUNCHERS.items():
        report.actions.extend(
            _launcher(claude, rel, module, repo, python or sys.executable, backup, dry_run)
        )
    return report


def _vendored(
    repo: Path, claude: Path, dry_run: bool, report: InstallReport
) -> list[tuple[str, Path]]:
    """Liens des skills tierces de vendor.json ; une source en échec est notée, pas fatale."""
    try:
        sources = vendor.sources(repo)
    except vendor.VendorError as exc:
        report.notes.append(f"Skills tierces ignorées : {exc}")
        return []
    links: list[tuple[str, Path]] = []
    for source in sources:
        try:
            done = vendor.checkout(source, claude / vendor.VENDOR_DIR, dry_run)
        except vendor.VendorError as exc:
            report.notes.append(f"Skills {', '.join(source.skills)} non installées : {exc}")
            continue
        report.actions.append(Action("vendor" if done.fetched else "unchanged", done.path))
        links += [(f"skills/{skill}", done.path / skill) for skill in source.skills]
    return links


def _install_tools(
    home: Path,
    skills: list[tuple[str, Path]],
    claude: Path,
    backup: _Backup,
    dry_run: bool,
    python: str,
    report: InstallReport,
) -> None:
    """Skills et hooks de Codex et d'agy, seulement si leur dossier personnel existe."""
    launcher = shlex.quote(str(claude / LAUNCHER))
    codex = gitops.codex_dir(home)
    if codex is None:
        report.notes.append(
            ".codex : $CODEX_HOME est hors de --home ; l'outil est ignoré pour ne rien écrire "
            "hors du dossier personnel visé."
        )
    tools = [
        (".codex", codex, ("skills",), _codex_hook),
        (".gemini", home / ".gemini", ("config", "skills"), _agy_hook),
    ]
    for label, root, parts, hook in tools:
        if root is None or not root.is_dir():
            continue
        why = _unsafe(home, root, parts)
        if why:
            report.notes.append(
                f"{label} : {why} ; l'outil est ignoré pour ne rien écrire hors de son dossier."
            )
            continue
        skills_dir = root.joinpath(*parts)
        for rel, source in skills:
            name = rel.removeprefix("skills/")
            target = skills_dir / name
            if target.is_symlink() and target.resolve() == source.resolve():
                report.actions.append(Action("unchanged", target, source))
                continue
            if target.exists() or target.is_symlink():
                key = f"{label}/{'/'.join(parts)}/{name}"
                report.actions.append(Action("backup", target, backup.path_for(key)))
                if not dry_run:
                    backup.move(target, key)
            report.actions.append(Action("link", target, source))
            if not dry_run:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(source)
        hooks_file = root / ("hooks.json" if label == ".codex" else "config/hooks.json")
        hook(hooks_file, launcher, dry_run, report)


def _unsafe(home: Path, root: Path, parts: tuple[str, ...]) -> str | None:
    """Raison d'ignorer un outil : un chemin d'écriture sortirait de son dossier (C19)."""
    agents = (home / ".agents").resolve()
    resolved = root.resolve()
    if resolved == agents or agents in resolved.parents:
        return f"son dossier se résout sous {agents}"
    path = root
    for part in parts:
        path = path / part
        if path.is_symlink():
            return f"{path} est un lien"
    if path.exists() and not path.is_dir():
        return f"{path} n'est pas un dossier"
    return None


def agy_hooks_text(launcher: str) -> str:
    command = f"{launcher} pre-bash factory-delegate --tool agy"
    block = {"matcher": "run_command", "hooks": [{"type": "command", "command": command}]}
    return json.dumps({"hooks": {"PreToolUse": [block]}}, indent=2) + "\n"


def codex_hooks_text(launcher: str) -> str:
    command = f"{launcher} pre-bash factory-delegate --tool codex"
    block = {"matcher": "Bash", "hooks": [{"type": "command", "command": command}]}
    return json.dumps({"hooks": {"PreToolUse": [block]}}, indent=2) + "\n"


def _own_file(target: Path, text: str, dry_run: bool, report: InstallReport) -> str:
    """Écrit un fichier de l'usine s'il manque. Rend « created », « same » ou « differs »."""
    if target.is_symlink() or target.exists():
        same = target.is_file() and not target.is_symlink() and target.read_text() == text
        report.actions.append(Action("unchanged" if same else "skipped", target))
        return "same" if same else "differs"
    report.actions.append(Action("hook", target))
    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    return "created"


def _agy_hook(target: Path, launcher: str, dry_run: bool, report: InstallReport) -> None:
    text = agy_hooks_text(launcher)
    if _own_file(target, text, dry_run, report) == "differs":
        report.notes.append(
            f"{target} existe déjà et n'est pas modifié. Ajoute ce bloc au tableau "
            f"PreToolUse de ses hooks :\n{text}"
        )


def _codex_hook(target: Path, launcher: str, dry_run: bool, report: InstallReport) -> None:
    state = _own_file(target, codex_hooks_text(launcher), dry_run, report)
    if state == "differs":
        report.notes.append(
            f"{target} existe déjà et n'est pas modifié. Ajoute ce bloc au tableau "
            f"PreToolUse de ses hooks :\n{codex_hooks_text(launcher)}"
        )
    if state == "created":
        report.notes.append(
            "Codex : lance `codex` une fois et accepte le hook de l'usine quand Codex le demande "
            "(approuver). Codex ne l'exécute pas avant ; toute modification de l'entrée "
            "redemande l'approbation."
        )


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
