"""Configuration des contrôles inchangée depuis le commit rouge (hors ticket d'outillage).

Sans cette règle, une porte s'affaiblit sans toucher aux tests : exclure un
fichier du formatage, réduire les règles du lint, vider le Makefile.
"""

from __future__ import annotations

import tomllib
from pathlib import Path, PurePosixPath

from factory import gitops

CONFIG_FILES = {
    "Makefile",
    ".gitleaks.toml",
    ".importlinter",
    "ruff.toml",
    ".ruff.toml",
    "mypy.ini",
    ".mypy.ini",
    "pytest.ini",
    "setup.cfg",
    "tox.ini",
    ".pre-commit-config.yaml",
}


def is_config_path(path: str) -> bool:
    p = PurePosixPath(path)
    return path in CONFIG_FILES or p.parts[:2] == (".github", "workflows")


def config_violations(project: Path, red: str) -> list[str]:
    """Fichiers de configuration des contrôles modifiés depuis red."""
    reasons = []
    for path in gitops.changed_since(project, red):
        if is_config_path(path):
            reasons.append(
                f"{path} : configuration des contrôles modifiée depuis le commit rouge "
                "(une porte ne s'affaiblit pas ; seul un ticket Kind: tooling la change)"
            )
        elif path == "pyproject.toml" and _tool_tables_differ(project, red):
            reasons.append(
                "pyproject.toml : section [tool.*] modifiée depuis le commit rouge "
                "(une porte ne s'affaiblit pas ; seul un ticket Kind: tooling la change)"
            )
    return reasons


def _tool_tables_differ(project: Path, red: str) -> bool:
    before = gitops.show(project, red, "pyproject.toml")
    current = project / "pyproject.toml"
    after = current.read_text(encoding="utf-8") if current.exists() else None
    return _tools(before) != _tools(after)


def _tools(text: str | None) -> object:
    if text is None:
        return None
    try:
        return tomllib.loads(text).get("tool")
    except tomllib.TOMLDecodeError:
        return "<pyproject illisible>"
