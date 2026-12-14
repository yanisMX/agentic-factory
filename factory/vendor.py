"""Skills tierces trop lourdes pour le dépôt : clonées à un tag épinglé, commit vérifié.

Le manifeste `vendor.json` (racine du dépôt) liste chaque source :
`{"nom": {"url": ..., "tag": ..., "commit": ..., "skills": [...]}}`.
Chaque source est clonée dans `<racine>/<nom>-<tag>`. Un commit différent de celui
du manifeste (tag déplacé) est refusé : rien n'est relié.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from factory import gitops

MANIFEST = "vendor.json"
VENDOR_DIR = "agentic-factory-vendor"


class VendorError(Exception):
    """Manifeste illisible, clone impossible ou commit inattendu."""


@dataclass(frozen=True)
class Source:
    name: str
    url: str
    tag: str
    commit: str
    skills: tuple[str, ...]


@dataclass(frozen=True)
class Checkout:
    source: Source
    path: Path
    fetched: bool  # False : déjà en place, au bon commit


def sources(repo: Path) -> list[Source]:
    path = repo / MANIFEST
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text())
        return [
            Source(name, s["url"], s["tag"], s["commit"], tuple(s["skills"]))
            for name, s in sorted(raw.items())
        ]
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise VendorError(f"{path} illisible : {exc}") from exc


def checkout(source: Source, root: Path, dry_run: bool) -> Checkout:
    """Clone la source au tag épinglé, sauf si elle est déjà là au bon commit."""
    dest = root / f"{source.name}-{source.tag}"
    if (dest / ".git").exists():
        found = gitops.head(dest)
        if found != source.commit:
            raise VendorError(
                f"{dest} est au commit {found}, attendu {source.commit} ; "
                "supprime ce dossier puis relance l'installation"
            )
        return Checkout(source, dest, fetched=False)
    if dest.exists():
        raise VendorError(f"{dest} existe sans être un clone ; supprime-le puis relance")
    if dry_run:
        return Checkout(source, dest, fetched=True)
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / f".{dest.name}.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        gitops.git(
            root,
            *("-c", "advice.detachedHead=false", "clone", "--quiet", "--depth", "1"),
            *("--branch", source.tag, source.url, str(tmp)),
        )
        found = gitops.head(tmp)
        if found != source.commit:
            raise VendorError(
                f"{source.url} {source.tag} pointe sur {found}, attendu {source.commit} ; "
                "le tag a bougé : vérifie la source avant de changer vendor.json"
            )
        missing = [s for s in source.skills if not (tmp / s / "SKILL.md").is_file()]
        if missing:
            raise VendorError(f"{source.name} {source.tag} : skill absente : {', '.join(missing)}")
    except (gitops.GitError, VendorError) as exc:
        shutil.rmtree(tmp, ignore_errors=True)
        raise VendorError(str(exc)) from exc
    tmp.rename(dest)
    return Checkout(source, dest, fetched=True)
