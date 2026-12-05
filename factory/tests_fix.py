"""Correction des tests par l'orchestrateur, à l'étape « code » d'un ticket.

Un test du commit rouge peut être faux (il contredit un test plus ancien, ou la spec).
Le développeur n'a pas le droit d'y toucher à l'étape « code ». L'orchestrateur le
corrige, puis cette commande commite les seuls fichiers de test, en commit `tests-fix-N`.
La garde du développeur prend alors ce commit comme nouvelle référence rouge.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from factory import gitops, journal
from factory.advance import _message
from factory.next_step import feature_dir
from factory.state import load_state
from factory.testdiff import is_test_path
from factory.tickets import load_tickets

AGENT = "orchestrator"


@dataclass(frozen=True)
class FixResult:
    ok: bool
    message: str
    sha: str | None = None


def commit_tests_fix(
    project: Path,
    feature: str,
    ticket: str,
    reason: str,
    tool: str | None = None,
    model: str | None = None,
) -> FixResult:
    if not reason.strip():
        return FixResult(False, "raison vide : dis quel test est faux et pourquoi")
    fdir = feature_dir(project, feature)
    if not fdir.is_dir():
        return FixResult(False, f"fonctionnalité introuvable : {fdir}")
    state = load_state(fdir, load_tickets(fdir))
    record = state.tickets.get(ticket)
    if record is None:
        return FixResult(False, f"ticket inconnu : {ticket}")
    phase = record.progress.phase
    if phase != "code":
        return FixResult(False, f"phase {phase} : un tests-fix manuel se fait en phase code")
    if gitops.latest_red(project, feature, ticket) is None:
        return FixResult(False, f"aucun commit rouge pour le ticket {ticket}")
    paths = [p for p in gitops.changed_since(project, "HEAD") if is_test_path(p)]
    if not paths:
        return FixResult(False, "aucun fichier de test modifié dans l'arbre de travail")
    done = sum(
        1
        for _, ph in gitops.factory_commits(project, feature, ticket)
        if ph.startswith("tests-fix")
    )
    label = f"tests-fix-{done + 1}"
    journal.append(
        project,
        f"{feature}/{ticket}",
        phase,
        f"tests-fix manuel ({label}) : {reason}",
        phase,
        tool,
        model,
    )
    body = f"Correction des tests par l'orchestrateur, à l'étape code.\n\n{reason}"
    message = _message(feature, ticket, label, "correction des tests", body, AGENT)
    sha = gitops.commit_paths(project, message, [*paths, journal.JOURNAL])
    return FixResult(True, f"factory({ticket}): {label} ({sha[:7]}) : {', '.join(paths)}", sha)
