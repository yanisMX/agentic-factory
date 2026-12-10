"""Seul module qui lance git."""

from __future__ import annotations

import hashlib
import os
import stat
import subprocess
from pathlib import Path

NOTES_REF = "refs/notes/factory"
USAGE_KEYS = ("Factory-Tokens", "Factory-Duration-Ms")


class GitError(Exception):
    """Une commande git a échoué."""


def git(project: Path, *args: str, stdin: str | None = None) -> str:
    result = subprocess.run(
        ["git", *args], cwd=project, input=stdin, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise GitError(f"git {' '.join(args)} : {result.stderr.strip()}")
    return result.stdout.strip()


def git_dir(project: Path) -> Path:
    return Path(git(project, "rev-parse", "--absolute-git-dir"))


def is_repo(path: Path) -> bool:
    try:
        git(path, "rev-parse", "--git-dir")
    except (GitError, FileNotFoundError, NotADirectoryError):
        return False
    return True


def head(project: Path) -> str:
    return git(project, "rev-parse", "HEAD")


def branch(project: Path) -> str:
    try:
        return git(project, "symbolic-ref", "--short", "HEAD")
    except GitError:
        return "(HEAD détachée)"


def stash_fingerprint(project: Path) -> str:
    return _sha(git(project, "stash", "list", "--format=%H"))


# Journal du projet (v2, ticket 04) : écrit par l'usine et par les LLM pendant un passage.
# Il échappe aux contrôles de périmètre ; un contrôle à part l'oblige à rester en ajout seul.
JOURNAL = "docs/journal.md"


def changed_paths(project: Path) -> list[str]:
    """Chemins modifiés, ajoutés, supprimés ou non suivis par rapport à HEAD (hors ignorés).

    Le journal du projet n'y figure pas (voir JOURNAL).
    """
    raw = subprocess.run(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    entries = raw.split("\0")
    paths: list[str] = []
    i = 0
    while i < len(entries):
        entry = entries[i]
        if not entry:
            i += 1
            continue
        status, path = entry[:2], entry[3:]
        if path != JOURNAL:
            paths.append(path)
        if "R" in status or "C" in status:
            i += 1  # chemin d'origine du renommage ou de la copie
        i += 1
    return paths


def show_head(project: Path, path: str) -> str | None:
    return show(project, "HEAD", path)


def show(project: Path, ref: str, path: str) -> str | None:
    """Contenu de path dans ref, ou None s'il n'y existe pas."""
    result = subprocess.run(
        ["git", "show", f"{ref}:{path}"], cwd=project, capture_output=True, text=True, check=False
    )
    return result.stdout if result.returncode == 0 else None


def files_at(project: Path, ref: str) -> list[str]:
    return git(project, "ls-tree", "-r", "--name-only", ref).splitlines()


def worktree_files(project: Path) -> list[str]:
    """Fichiers suivis et non suivis (hors ignorés) de l'arbre de travail."""
    tracked = git(project, "ls-files").splitlines()
    untracked = git(project, "ls-files", "--others", "--exclude-standard").splitlines()
    return sorted({p for p in tracked + untracked if p and (project / p).is_file()})


def meta_fingerprint(project: Path) -> str:
    """Empreinte de la configuration locale et des hooks Git du dépôt."""
    gdir = git_dir(project)
    parts = [(gdir / "config").read_text(errors="replace")]
    exclude = gdir / "info" / "exclude"  # exclusions locales : un agent y cacherait un fichier
    parts.append(exclude.read_text(errors="replace") if exclude.is_file() else "")
    if exclude.exists() and not exclude.is_file():
        parts.append("!")
    hooks = gdir / "hooks"
    if hooks.is_dir():
        for hook in sorted(hooks.iterdir()):
            if hook.is_file():
                parts.append(f"{hook.name}\n{hook.read_text(errors='replace')}")
    return _sha("\n--\n".join(parts))


CLI_DIRS = (".codex", ".agents")  # config, hooks, skills, règles, workflows des CLI
CLI_MAX_BYTES = 128 * 1024 * 1024  # taille totale lue pour l'empreinte
CLI_MAX_FILES = 2000
_BLOCK = 64 * 1024


class ConfigTooBig(GitError):
    """`.codex/` ou `.agents/` dépasse le plafond de taille ou de nombre de fichiers."""


def _file_digest(path: Path) -> str:
    """Empreinte du fichier entier, lu par blocs (mémoire bornée) ; jamais un lien."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return "!"
    digest = hashlib.sha256()
    with os.fdopen(fd, "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            return "!"
        while block := handle.read(_BLOCK):
            digest.update(block)
    return digest.hexdigest()


def _entry(path: Path) -> str:
    if path.is_symlink():  # le texte du lien compte, jamais sa cible
        return "link " + os.readlink(path)
    if not path.is_file():
        return "dir" if path.is_dir() else "other"
    exec_bit = "x" if path.stat().st_mode & 0o111 else "-"  # le bit exécutable compte
    return f"file {exec_bit} " + _file_digest(path)


def codex_dir(home: Path) -> Path | None:
    """Dossier de Codex : `$CODEX_HOME` seulement pour le vrai dossier personnel ou sous `home`.

    None quand `$CODEX_HOME` sort de `home` : ni `install` ni l'empreinte ne le visent (C19).
    """
    env = os.environ.get("CODEX_HOME")
    if not env:
        return home / ".codex"
    chosen, base = Path(env).resolve(), home.resolve()
    if base == Path.home().resolve() or base in chosen.parents or chosen == base:
        return Path(env)
    return None


def user_hook_files() -> list[Path]:
    """Fichiers de hooks de l'utilisateur lus par agy et Codex (`$CODEX_HOME` pour Codex)."""
    codex = codex_dir(Path.home()) or Path.home() / ".codex"
    return [Path.home() / ".gemini" / "config" / "hooks.json", codex / "hooks.json"]


def cli_config_paths() -> str:
    """Dossiers du projet et hooks de l'utilisateur, pour les messages de refus."""
    return ", ".join([*CLI_DIRS, *map(str, user_hook_files())])


def cli_config_fingerprint(project: Path) -> str:
    """Empreinte de `.codex/` et `.agents/` du projet, suivis ou non par Git.

    Tout fichier compte, lu en entier par blocs. Un lien compte par son texte, sans être suivi.
    """
    parts = []
    for hook in user_hook_files():
        try:
            if hook.is_file() and not hook.is_symlink():
                os.close(os.open(hook, os.O_RDONLY | os.O_NONBLOCK))  # droits : refus nommé
            parts.append(f"{hook}\n{_entry(hook)}")
        except OSError as exc:  # droits, fichier retiré
            raise ConfigTooBig(f"{hook} : illisible ({exc})") from exc
    files = total = 0
    for top in CLI_DIRS:
        root = project / top
        if root.is_symlink() or (root.exists() and not root.is_dir()):
            parts.append(f"{top}\n{_entry(root)}")
            continue
        if not root.is_dir():  # un dossier vide et un dossier absent se valent
            continue
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            dirnames.sort()
            here = Path(dirpath)
            for name in sorted(filenames + [d for d in dirnames if (here / d).is_symlink()]):
                files += 1
                try:
                    info = (here / name).lstat()
                    total += info.st_size if stat.S_ISREG(info.st_mode) else 0
                    entry = _entry(here / name)
                except OSError as exc:  # fichier retiré pendant le parcours
                    raise ConfigTooBig(
                        f"{here / name} : illisible pendant le parcours ({exc})"
                    ) from exc
                if files > CLI_MAX_FILES or total > CLI_MAX_BYTES:
                    raise ConfigTooBig(
                        f"{', '.join(CLI_DIRS)} : plus de {CLI_MAX_FILES} fichiers ou "
                        f"{CLI_MAX_BYTES >> 20} Mio : réduire ces dossiers ou les sortir du projet"
                    )
                parts.append(f"{(here / name).relative_to(project)}\n{entry}")
            files += sum(1 for d in dirnames if not (here / d).is_symlink())  # dossiers ordinaires
            if files > CLI_MAX_FILES:
                raise ConfigTooBig(
                    f"{', '.join(CLI_DIRS)} : plus de {CLI_MAX_FILES} fichiers ou dossiers : "
                    "réduire ces dossiers ou les sortir du projet"
                )
    return _sha("\n--\n".join(parts))


def changed_since(project: Path, ref: str) -> list[str]:
    """Chemins qui diffèrent de ref dans l'arbre de travail, fichiers non suivis compris.

    Le journal du projet n'y figure pas (voir JOURNAL).
    """
    tracked = git(project, "diff", "--name-only", ref).splitlines()
    untracked = git(project, "ls-files", "--others", "--exclude-standard").splitlines()
    return sorted({p for p in tracked + untracked if p and p != JOURNAL})


def commit_all(project: Path, message: str) -> str:
    git(project, "add", "-A")
    git(project, "commit", "-q", "-F", "-", stdin=message)
    return head(project)


def commit_paths(project: Path, message: str, paths: list[str]) -> str:
    git(project, "add", "--", *paths)
    git(project, "commit", "-q", "-F", "-", "--", *paths, stdin=message)
    return head(project)


def add_note(project: Path, sha: str, text: str) -> None:
    """Ajoute une note de l'usine ; échoue si le commit en a déjà une."""
    git(project, "notes", f"--ref={NOTES_REF}", "add", "-F", "-", sha, stdin=text)


def feature_commits(project: Path, feature: str, limit: int = 500) -> list[dict[str, str]]:
    """Lignes `Factory-*` des commits d'advance de la fonctionnalité, récents d'abord.

    S'y ajoutent `sha` et `time`, la date du commit en secondes.

    Un commit porte sa fonctionnalité dans `Factory-Feature`. Un ancien commit, sans
    cette ligne, appartient à la fonctionnalité dont il a modifié le state.json : advance
    l'écrit à chaque passage.
    """
    log = git(
        project, "log", f"-n{limit}", f"--notes={NOTES_REF}", "--format=%H%x00%ct%x00%B%x00%N%x1e"
    )
    legacy: set[str] | None = None
    found = []
    for entry in log.split("\x1e"):
        if "\x00" not in entry:
            continue
        sha, time, body, note = entry.strip().split("\x00", 3)
        trailers = dict(
            line.split(": ", 1) for line in body.splitlines() if line.startswith("Factory-")
        )
        # Une note ne complète que l'usage : elle ne peut changer ni phase, ni agent, ni ticket.
        for line in note.splitlines():
            key, _, value = line.partition(": ")
            if key in USAGE_KEYS:
                trailers.setdefault(key, value)
        if "Factory-Phase" not in trailers or "Factory-Ticket" not in trailers:
            continue
        if "Factory-Feature" in trailers:
            if trailers["Factory-Feature"] != feature:
                continue
        else:
            if legacy is None:
                legacy = _commits_touching(project, f"docs/features/{feature}/state.json", limit)
            if sha not in legacy:
                continue
        found.append({**trailers, "sha": sha, "time": time})
    return found


def factory_commits(
    project: Path, feature: str, ticket: str, limit: int = 500
) -> list[tuple[str, str]]:
    """(sha, phase) des commits d'advance d'un ticket de la fonctionnalité, récents d'abord."""
    return [
        (c["sha"], c["Factory-Phase"])
        for c in feature_commits(project, feature, limit)
        if c["Factory-Ticket"] == ticket
    ]


def _commits_touching(project: Path, path: str, limit: int) -> set[str]:
    return set(git(project, "log", f"-n{limit}", "--format=%H", "--", path).splitlines())


def latest_red(project: Path, feature: str, ticket: str) -> str | None:
    """Dernier commit rouge (red ou tests-fix-N) d'un ticket de la fonctionnalité."""
    for sha, phase in factory_commits(project, feature, ticket):
        if phase == "red" or phase.startswith("tests-fix"):
            return sha
    return None


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def shortcut_markers(project: Path) -> int:
    """Commentaires `shortcut:` des fichiers suivis (dette assumée, convention ponytail)."""
    result = subprocess.run(
        ["git", "grep", "-c", "-E", r"(#|//|/\*) ?shortcut:"],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )
    return sum(int(line.rsplit(":", 1)[1]) for line in result.stdout.splitlines() if ":" in line)
