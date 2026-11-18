"""Statistiques des défauts bloquants relevés par les reviews."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from factory.reviews import ReviewFormatError, parse_review, review_ticket, reviews_dir


@dataclass(frozen=True)
class Stats:
    by_category: dict[str, int] = field(default_factory=dict)
    by_ticket: dict[str, int] = field(default_factory=dict)
    unreadable: list[str] = field(default_factory=list)


def blocking_defects(project: Path, feature: str) -> Stats:
    categories: Counter[str] = Counter()
    tickets: Counter[str] = Counter()
    unreadable: list[str] = []
    for path in sorted(reviews_dir(project, feature).glob("*.md")):
        try:
            review = parse_review(path)
        except ReviewFormatError:
            unreadable.append(path.name)
            continue
        ticket = review_ticket(path) or path.stem
        for defect in review.blocking:
            categories[defect.category] += 1
            tickets[ticket] += 1
    return Stats(dict(categories), dict(tickets), unreadable)


@dataclass
class AgentPasses:
    passes: int = 0
    refused: int = 0
    tokens: int = 0
    duration_ms: int = 0
    unknown_tokens: int = 0
    unknown_duration: int = 0


def pass_stats(project: Path, feature: str) -> dict[str, AgentPasses]:
    raise NotImplementedError
