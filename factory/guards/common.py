"""Règles communes à tous les agents."""

from __future__ import annotations

import re

from factory import gitops, journal, roles_store, snapshot
from factory.guards import GuardContext, Verdict

_STATUS = re.compile(r"^Status:\s*(.*?)\s*$", re.M)


def check_common(ctx: GuardContext) -> Verdict:
    snap = snapshot.load(ctx.project)
    # L'instantané porte sur le passage d'un ticket ; la correspondance de l'agent
    # est vérifiée par le hook (agent_type contre current.json).
    if snap is None or (snap.feature, snap.ticket) != (ctx.feature, ctx.ticket):
        return Verdict(False, [f"aucun instantané pour {ctx.feature}/{ctx.ticket} : lancer next"])
    reasons: list[str] = []
    p = ctx.project
    if gitops.head(p) != snap.head:
        reasons.append("HEAD a changé pendant le passage (commit, reset ou rebase d'agent)")
    if gitops.branch(p) != snap.branch:
        reasons.append(f"la branche a changé : {snap.branch} → {gitops.branch(p)}")
    if gitops.stash_fingerprint(p) != snap.stash:
        reasons.append("la pile de stash a changé pendant le passage")
    if gitops.meta_fingerprint(p) != snap.git_meta:
        reasons.append(
            "la configuration ou les hooks Git du projet ont changé : annuler le changement"
        )
    if snap.roles_config is not None and roles_store.fingerprint(p) != snap.roles_config:
        reasons.append(
            "la table des rôles a changé (config.toml) : annuler le changement, "
            "ou le faire entre deux tickets"
        )
    try:
        cli_changed = snap.cli_config is not None and (
            gitops.cli_config_fingerprint(p) != snap.cli_config
        )
    except gitops.ConfigTooBig as exc:
        reasons.append(str(exc))
        cli_changed = False
    if cli_changed:
        paths = ", ".join(gitops.CLI_DIRS)
        reasons.append(f"la configuration des CLI a changé ({paths}) : annuler le changement")
    reasons.extend(_factory_reasons(ctx, snap.factory_commit))
    reasons.extend(_bookkeeping_reasons(ctx))
    reasons.extend(journal.append_only_violations(p))
    return Verdict(not reasons, reasons)


def _factory_reasons(ctx: GuardContext, recorded: str | None) -> list[str]:
    root = ctx.factory_root
    if recorded is None or not gitops.is_repo(root):
        return [f"l'usine ({root}) n'est pas un dépôt Git versionné"]
    reasons = []
    if gitops.head(root) != recorded:
        reasons.append("l'usine a un nouveau commit depuis l'instantané")
    if gitops.changed_paths(root):
        reasons.append("l'usine contient des modifications non commitées")
    return reasons


def _bookkeeping_reasons(ctx: GuardContext) -> list[str]:
    feature_rel = f"docs/features/{ctx.feature}"
    reasons = []
    for path in gitops.changed_paths(ctx.project):
        if path == f"{feature_rel}/state.json":
            reasons.append(f"{path} a été modifié : seul advance l'écrit")
        elif path.startswith(f"{feature_rel}/tickets/") and path.endswith(".md"):
            before = gitops.show_head(ctx.project, path)
            if before is None:
                reasons.append(f"{path} : ticket ajouté pendant un passage d'agent")
                continue
            now_file = ctx.project / path
            now = now_file.read_text() if now_file.exists() else ""
            if _status(before) != _status(now):
                reasons.append(f"{path} : ligne Status modifiée, seul advance l'écrit")
    return reasons


def _status(text: str) -> str | None:
    match = _STATUS.search(text)
    return match.group(1) if match else None
