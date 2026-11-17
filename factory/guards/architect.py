"""Architecte sur un ticket : documentation seulement (docs), types d'interface (prep)."""

from __future__ import annotations

from factory import gitops
from factory.guards import GuardContext, Verdict


def is_doc_path(path: str) -> bool:
    return path.startswith("docs/") or path.endswith(".md")


def check_architect(ctx: GuardContext, kind: str) -> Verdict:
    if kind == "prep":
        from factory.guards.prep import check_prep

        return check_prep(ctx)
    touched = [p for p in gitops.changed_paths(ctx.project) if not is_doc_path(p)]
    if touched:
        return Verdict(
            False,
            [
                "ticket de documentation : seuls des documents changent ; "
                f"modifié : {', '.join(touched)}"
            ],
        )
    return Verdict(True)
