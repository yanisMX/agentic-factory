"""Agents en lecture seule : l'arbre de travail doit rester inchangé."""

from __future__ import annotations

from factory import gitops
from factory.guards import GuardContext, Verdict


def check_read_only(ctx: GuardContext) -> Verdict:
    touched = [p for p in gitops.changed_paths(ctx.project) if p not in ctx.allowed_paths]
    if not touched:
        return Verdict(True)
    return Verdict(False, [f"{ctx.agent} est en lecture seule ; modifié : {', '.join(touched)}"])
