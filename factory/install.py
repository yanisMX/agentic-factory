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
# Dossiers de skills des autres outils (relatifs au dossier personnel), posés si l'outil existe.
TOOL_SKILLS = {".codex": ".codex/skills", ".gemini": ".gemini/config/skills"}
# Jamais touchés (menace C19) : auth.json, config.toml, hooks.json de Codex, réglages et jetons
# d'agy, `~/.agents/skills`. Seuls les dossiers de skills et deux fichiers de l'usine sont écrits.
AGY_HOOKS = ".gemini/config/hooks.json"
CODEX_HOOKS = ".codex/factory.config.toml"


class InstallRefused(Exception):
    """Installation refusée (cible protégée ou vrai dossier personnel en test)."""


@dataclass(frozen=True)
class Action:
    kind: str  # link, backup, unchanged, launcher, skipped, unlink, hook, hint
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

    _install_tools(home, repo, claude, backup, dry_run, python or sys.executable, report)
    report.actions.extend(_stale_agent_links(claude, repo, dry_run))
    for rel, module in LAUNCHERS.items():
        report.actions.extend(
            _launcher(claude, rel, module, repo, python or sys.executable, backup, dry_run)
        )
    return report


def _install_tools(
    home: Path,
    repo: Path,
    claude: Path,
    backup: _Backup,
    dry_run: bool,
    python: str,
    report: InstallReport,
) -> None:
    """Skills et hooks de Codex et d'agy, seulement si leur dossier personnel existe."""
    skills = [(rel, src) for rel, src in plan(repo) if rel.startswith("skills/")]
    skipped: set[str] = set()
    for tool_dir, skills_dir in TOOL_SKILLS.items():
        if not (home / tool_dir).is_dir():
            continue
        if _linked_below(home, tool_dir, skills_dir):
            report.notes.append(
                f"{tool_dir} : un dossier de {skills_dir} est un lien ; l'outil est ignoré "
                "pour ne rien écrire hors de son dossier."
            )
            skipped.add(tool_dir)
            continue
        for rel, source in skills:
            name = rel.removeprefix("skills/")
            target = home / skills_dir / name
            if target.is_symlink() and target.resolve() == source.resolve():
                report.actions.append(Action("unchanged", target, source))
                continue
            if target.exists() or target.is_symlink():
                key = f"{skills_dir}/{name}"
                report.actions.append(Action("backup", target, backup.path_for(key)))
                if not dry_run:
                    backup.move(target, key)
            report.actions.append(Action("link", target, source))
            if not dry_run:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.symlink_to(source)
    launcher = shlex.quote(str(claude / LAUNCHER))
    if (home / ".gemini").is_dir() and ".gemini" not in skipped:
        _agy_hook(home / AGY_HOOKS, launcher, dry_run, report)
    if (home / ".codex").is_dir() and ".codex" not in skipped:
        _codex_hook(home / CODEX_HOOKS, launcher, dry_run, report)


def _linked_below(home: Path, tool_dir: str, skills_dir: str) -> bool:
    """Un dossier sous celui de l'outil, jusqu'aux skills, est un lien (critère 5, C19)."""
    path = home / tool_dir
    for part in Path(skills_dir).relative_to(tool_dir).parts:
        path = path / part
        if path.is_symlink():
            return True
    return False


def agy_hooks_text(launcher: str) -> str:
    command = f"{launcher} pre-bash factory-delegate --tool agy"
    block = {"matcher": "run_command", "hooks": [{"type": "command", "command": command}]}
    return json.dumps({"hooks": {"PreToolUse": [block]}}, indent=2) + "\n"


def codex_hooks_text(launcher: str) -> str:
    command = f"{launcher} pre-bash factory-delegate --tool codex"
    return (
        "# Généré par factory install : ne pas modifier à la main.\n"
        "[[hooks.PreToolUse]]\n"
        'matcher = "Bash"\n\n'
        "[[hooks.PreToolUse.hooks]]\n"
        'type = "command"\n'
        f"command = {json.dumps(command)}\n"
    )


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
        report.notes.append(f"{target} existe déjà avec un autre contenu : il n'est pas modifié.")
    if state == "created":
        report.notes.append(
            "Codex : approuve le hook de l'usine une fois. Lance `codex -p factory`, ouvre la "
            "liste des hooks et approuve le hook `pre-bash` ; Codex ne l'exécute pas avant."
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
