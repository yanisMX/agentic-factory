"""Statistiques des défauts bloquants relevés par les reviews."""

from __future__ import annotations

import statistics
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from factory import gitops
from factory.reviews import ReviewFormatError, parse_review, review_ticket, reviews_dir


@dataclass(frozen=True)
class Stats:
    by_category: dict[str, int] = field(default_factory=dict)
    by_ticket: dict[str, int] = field(default_factory=dict)
    by_review: dict[str, int] = field(default_factory=dict)
    unreadable: list[str] = field(default_factory=list)


def blocking_defects(project: Path, feature: str) -> Stats:
    categories: Counter[str] = Counter()
    tickets: Counter[str] = Counter()
    by_review: dict[str, int] = {}
    unreadable: list[str] = []
    for path in sorted(reviews_dir(project, feature).glob("*.md")):
        try:
            review = parse_review(path)
        except ReviewFormatError:
            unreadable.append(path.name)
            continue
        ticket = review_ticket(path) or path.stem
        by_review[path.name] = len(review.blocking)
        for defect in review.blocking:
            if defect.category:
                categories[defect.category] += 1
            tickets[ticket] += 1
    return Stats(dict(categories), dict(tickets), by_review, unreadable)


@dataclass
class AgentPasses:
    passes: int = 0
    refused: int = 0
    tokens: int = 0
    duration_ms: int = 0
    unknown_tokens: int = 0
    unknown_duration: int = 0


def pass_stats(project: Path, feature: str) -> dict[str, AgentPasses]:
    """Passages par agent (voir `_pass_stats`)."""
    return _pass_stats(project, feature, "Factory-Agent", "?")


def tool_stats(project: Path, feature: str) -> dict[str, AgentPasses]:
    """Passages par outil (`Factory-Tool`) ; sans la ligne, l'outil est « inconnu »."""
    return _pass_stats(project, feature, "Factory-Tool", "inconnu")


def _pass_stats(project: Path, feature: str, key: str, default: str) -> dict[str, AgentPasses]:
    """Passages d'agents d'une fonctionnalité, lus dans les commits d'advance.

    Un passage sans `Factory-Tokens` ou `Factory-Duration-Ms` est compté comme inconnu,
    jamais comme 0 : un total partiel ne doit pas passer pour un total complet.
    """
    by_agent: dict[str, AgentPasses] = {}
    for commit in reversed(gitops.feature_commits(project, feature)):
        agent = commit.get(key, default)
        row = by_agent.setdefault(agent, AgentPasses())
        row.passes += 1
        phase = commit["Factory-Phase"]
        if phase.startswith("attempt-") or phase == "blocked":
            row.refused += 1
        tokens = _int(commit.get("Factory-Tokens"))
        duration = _int(commit.get("Factory-Duration-Ms"))
        if tokens is None:
            row.unknown_tokens += 1
        else:
            row.tokens += tokens
        if duration is None:
            row.unknown_duration += 1
        else:
            row.duration_ms += duration
    return by_agent


def _int(value: str | None) -> int | None:
    return int(value) if value is not None and value.isdigit() else None


@dataclass
class PhaseDurations:
    durations: list[int] = field(default_factory=list)  # secondes, passages datés
    unknown: int = 0  # premier passage de la fonctionnalité : pas de précédent
    agent_ms: int = 0
    unknown_agent: int = 0

    @property
    def median(self) -> float | None:
        return statistics.median(self.durations) if self.durations else None

    @property
    def maximum(self) -> int | None:
        return max(self.durations, default=None)


def phase_durations(project: Path, feature: str) -> dict[str, PhaseDurations]:
    """Durée réelle de chaque passage : de l'advance précédent de la fonctionnalité au sien.

    L'orchestrateur traite les passages un par un, donc l'intervalle couvre ce passage.
    """
    by_phase: dict[str, PhaseDurations] = {}
    previous: int | None = None
    for commit in reversed(gitops.feature_commits(project, feature)):
        row = by_phase.setdefault(commit["Factory-Phase"], PhaseDurations())
        time = int(commit["time"])
        if previous is None:
            row.unknown += 1
        else:
            row.durations.append(time - previous)
        previous = time
        agent = _int(commit.get("Factory-Duration-Ms"))
        if agent is None:
            row.unknown_agent += 1
        else:
            row.agent_ms += agent
    return by_phase
