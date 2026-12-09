"""Lecture et écriture sûres d'un fichier que l'agent délégué peut modifier."""

from __future__ import annotations

import json
import os
import stat
import tempfile
from pathlib import Path

MAX_BYTES = 1 << 20  # 1 Mio


def read_text_safe(path: Path, limit: int = MAX_BYTES) -> str | None:
    """Texte du fichier, ou None : lien, FIFO ou autre non régulier, trop gros, illisible."""
    try:
        # NOFOLLOW refuse un lien ; NONBLOCK évite d'attendre sur une FIFO
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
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
