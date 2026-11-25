"""Usage d'un passage, rattaché après coup par une note Git.

Une note ne déplace ni HEAD ni l'arbre de travail : la commande reste sûre
entre `next` et `advance`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from factory import gitops
from factory.advance import usage_problems, usage_trailers


@dataclass(frozen=True)
class UsageResult:
    ok: bool
    message: str


def record_usage(
    project: Path, feature: str, ticket: str, tokens: int | None, duration_ms: int | None
) -> UsageResult:
    """Rattache l'usage au dernier passage d'agent du ticket, accepté ou refusé."""
    problems = usage_problems(tokens, duration_ms)
    if tokens is None and duration_ms is None:
        problems.append("donner au moins --tokens ou --duration-ms")
    if problems:
        return UsageResult(False, " ; ".join(problems))
    for commit in gitops.feature_commits(project, feature):
        if commit["Factory-Ticket"] == ticket and commit.get("Factory-Agent", "").startswith(
            "factory-"
        ):
            break
    else:
        return UsageResult(False, f"aucun passage d'agent pour {feature}/{ticket}")
    sha, phase = commit["sha"], commit["Factory-Phase"]
    if any(key in commit for key in gitops.USAGE_KEYS):
        return UsageResult(False, f"le passage {phase} ({sha[:7]}) a déjà un usage")
    gitops.add_note(project, sha, usage_trailers(tokens, duration_ms))
    return UsageResult(True, f"usage rattaché au passage {phase} ({sha[:7]})")
