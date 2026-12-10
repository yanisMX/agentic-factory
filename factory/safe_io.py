"""Lecture et écriture sûres d'un fichier que l'agent délégué peut modifier."""

from __future__ import annotations

import contextlib
import json
import os
import secrets
import stat
import tempfile
from pathlib import Path

MAX_BYTES = 1 << 20  # 1 Mio


def read_text_safe(
    path: Path | str, limit: int = MAX_BYTES, dir_fd: int | None = None
) -> str | None:
    """Texte du fichier, ou None : lien, FIFO ou autre non régulier, trop gros, illisible."""
    try:
        # NOFOLLOW refuse un lien ; NONBLOCK évite d'attendre sur une FIFO
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dir_fd)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        with os.fdopen(fd, "rb", closefd=False) as fh:
            raw = fh.read(limit + 1)
        return None if len(raw) > limit else raw.decode("utf-8")
    except (OSError, ValueError):
        return None
    finally:
        os.close(fd)


def read_json_safe(path: Path, limit: int = MAX_BYTES) -> object | None:
    """JSON du fichier, ou None : refus de `read_text_safe`, JSON invalide ou trop imbriqué."""
    text = read_text_safe(path, limit)
    if text is None:
        return None
    try:
        data: object = json.loads(text)
        return data
    except (ValueError, RecursionError):  # un JSON de moins de 1 Mio peut épuiser la pile
        return None


def write_text_atomic(path: Path, text: str) -> None:
    """Écrit via un temporaire exclusif puis `os.replace` (remplace un lien sans le suivre)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f"{path.stem}.", suffix=".tmp")
    try:
        try:
            fh = os.fdopen(fd, "w", encoding="utf-8")
        except BaseException:
            os.close(fd)
            raise
        with fh:
            fh.write(text)
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def write_text_atomic_at(dir_fd: int, name: str, text: str) -> None:
    """Comme `write_text_atomic`, dans le dossier ouvert `dir_fd` : aucun chemin n'est re-résolu."""
    temp = f".{name}.{secrets.token_hex(8)}.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    fd = os.open(temp, flags, 0o600, dir_fd=dir_fd)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(temp, name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temp, dir_fd=dir_fd)
        raise
