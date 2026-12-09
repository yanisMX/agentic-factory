"""Prompt d'un rôle délégué, pur : corps de agents/<rôle>.md et brief de factory next."""

from __future__ import annotations

import re

from factory.next_step import Step

_FRONTMATTER = re.compile(r"\A---\n.*?\n---[ \t]*(?:\n|\Z)", re.DOTALL)
_CLAUDE_ONLY = re.compile(
    r"^[ \t]*<!-- factory:claude-only -->.*?<!-- /factory:claude-only -->[ \t]*\n?",
    re.DOTALL | re.MULTILINE,
)


def role_body(agent_markdown: str) -> str:
    """Retire le frontmatter et chaque bloc <!-- factory:claude-only --> … <!-- /… -->."""
    return _CLAUDE_ONLY.sub("", _FRONTMATTER.sub("", agent_markdown, count=1)).strip()


def preloaded_skills(agent_markdown: str) -> list[str]:
    """Liste `skills:` du frontmatter."""
    match = _FRONTMATTER.match(agent_markdown)
    skills: list[str] = []
    listing = False
    for line in (match.group(0) if match else "").splitlines():
        if line.startswith("skills:"):
            listing = True
        elif listing:
            item = re.match(r"\s+-\s+(\S+)\s*$", line)
            if item is None:
                break
            skills.append(item.group(1))
    return skills


def build(
    agent_markdown: str,
    step: Step,
    *,
    red_commit: str | None,
    skills_root: str,
    scratch_dir: str | None,
) -> str:
    """Corps du rôle, skills à lire, brief au format de factory next, dossier de mutation."""
    parts = [role_body(agent_markdown)]
    skills = preloaded_skills(agent_markdown)
    if skills:
        listing = "\n".join(f"- {skills_root}/{name}/SKILL.md" for name in skills)
        parts.append(f"## Skills à lire d'abord\n\n{listing}")
    brief = [f"Agent : {step.agent}", f"Ticket {step.ticket} — phase : {step.phase}", "→ Lire :"]
    brief += [f"   - {path}" for path in step.read]
    if red_commit:
        brief.append(f"→ Commit rouge : {red_commit}")
    parts.append("## Brief\n\n" + "\n".join(brief))
    if scratch_dir:
        parts.append(
            "## Dossier temporaire\n\nTu peux écrire seulement dans ce dossier, pour les copies "
            f"d'une mutation : {scratch_dir}\n"
            "Si ta sandbox refuse l'écriture, note « mutation non rejouée : sandbox »."
        )
    return "\n\n".join(parts) + "\n"
