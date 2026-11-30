"""Un fichier source hors du plan exige une note dans « Changements d'architecture ».

La règle F-009 reposait sur la parole de l'agent : au durcissement de kanban-agent,
l'ingénieur a dit avoir noté un module hors du plan sans toucher au fichier.
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath

from factory import gitops
from factory.guards.config import is_config_path
from factory.testdiff import is_test_path

CODE_SUFFIXES = {
    ".py", ".pyi", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".go", ".rs", ".java",
    ".kt", ".rb", ".php", ".c", ".h", ".cc", ".cpp", ".hpp", ".cs", ".swift", ".sh",
    ".sql", ".html", ".css", ".vue", ".svelte",
}  # fmt: skip
_SECTION = re.compile(r"^##\s+(?:\d+\.\s*)?Changements d'architecture\s*$", re.M)
_NEXT = re.compile(r"^##\s", re.M)


def is_source_path(path: str) -> bool:
    p = PurePosixPath(path)
    return (
        p.suffix in CODE_SUFFIXES
        and p.parts[0] != "docs"
        and not is_test_path(path)
        and not is_config_path(path)
    )


def changes_section(text: str | None) -> str | None:
    """Texte de la section « Changements d'architecture », ou None sans section."""
    if text is None:
        return None
    match = _SECTION.search(text)
    if match is None:
        return None
    end = _NEXT.search(text, match.end())
    return text[match.end() : end.start() if end else len(text)].strip()


def architecture_note_violations(project: Path, feature: str) -> list[str]:
    """Fichiers source du passage absents du plan, sans section modifiée."""
    rel = f"docs/features/{feature}/architecture.md"
    current_file = project / rel
    current = current_file.read_text(encoding="utf-8") if current_file.exists() else ""
    unplanned = [p for p in gitops.changed_paths(project) if is_source_path(p) and p not in current]
    if not unplanned:
        return []
    if changes_section(gitops.show_head(project, rel)) != changes_section(current):
        return []
    return [
        f"fichiers source absents de {rel} : {', '.join(unplanned)} ; noter le changement "
        "dans la section « Changements d'architecture » (règle F-009)"
    ]
