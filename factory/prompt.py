"""Prompt d'un rôle délégué, pur : corps de agents/<rôle>.md et brief de factory next."""

from __future__ import annotations

from factory.next_step import Step


def role_body(agent_markdown: str) -> str:
    """Retire le frontmatter et chaque bloc <!-- factory:claude-only --> … <!-- /… -->."""
    raise NotImplementedError


def preloaded_skills(agent_markdown: str) -> list[str]:
    """Liste `skills:` du frontmatter."""
    raise NotImplementedError


def build(
    agent_markdown: str,
    step: Step,
    *,
    red_commit: str | None,
    skills_root: str,
    scratch_dir: str | None,
) -> str:
    """Corps du rôle, skills à lire, brief au format de factory next, dossier de mutation."""
    raise NotImplementedError
