"""factory delegate : prépare un passage délégué, puis le termine (contenu au ticket 06)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from factory.launch import LaunchResult
from factory.next_step import Step
from factory.snapshot import DEFAULT_FACTORY_ROOT
from factory.tools import PassSpec


@dataclass(frozen=True)
class Prepared:
    spec: PassSpec
    step: Step
    report_path: Path  # .factory/delegate/<feature>-<ticket>-<n>.md
    n: int
    substituted: bool  # --tool ou --model différent de la table


@dataclass(frozen=True)
class DelegateResult:
    exit_code: int  # 0 rapport écrit, 75 quota, 1 erreur ou durée dépassée
    message: str  # chemin du rapport, ou raison ; heure de remise à zéro


class DelegateRefused(Exception):
    """Passage refusé avant tout lancement (code 1)."""


def prepare(
    project: Path,
    feature: str,
    ticket: str,
    tool: str | None = None,
    model: str | None = None,
    factory_root: Path = DEFAULT_FACTORY_ROOT,
) -> Prepared:
    """Relit l'étape, résout le réglage, construit le prompt ; lève DelegateRefused."""
    raise NotImplementedError


def finish(project: Path, prepared: Prepared, result: LaunchResult) -> DelegateResult:
    """Rapport, conversation, passage en attente, journal, verrou, code de sortie."""
    raise NotImplementedError
