"""Fichiers de review : nom attendu, lecture du statut et des défauts."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from factory import gitops
from factory.machine import Progress
from factory.state import FeatureState

_STATUS = re.compile(r"^Status:\s*(\S+)\s*$", re.M)
# Format minimal (v2) : `- [blocking|minor] texte`. La catégorie et `[tests]` du format v1
# restent lus, pour les revues déjà écrites.
_DEFECT = re.compile(r"^\s*[-*]\s*\[(blocking|minor)\]\s*(?:\[([^\]]+)\]\s*)?(\[tests\])?\s*(.*)$")
_SECTION = re.compile(r"^##\s+(.*?)\s*$")
_REVIEW_FILE = re.compile(r"^(\d+)-(?:security-)?\d+\.md$")
VERDICTS = ("clean", "blocking")


class ReviewFormatError(Exception):
    """Fichier de review mal formé ou incohérent."""


@dataclass(frozen=True)
class Defect:
    severity: str
    category: str
    targets_tests: bool
    text: str
    section: str


@dataclass(frozen=True)
class Review:
    status: str
    defects: list[Defect] = field(default_factory=list)

    @property
    def blocking(self) -> list[Defect]:
        return [d for d in self.defects if d.severity == "blocking"]

    @property
    def targets_tests(self) -> bool:
        return any(d.targets_tests for d in self.blocking)


def reviews_dir(project: Path, feature: str) -> Path:
    return project / "docs" / "features" / feature / "reviews"


def expected_review(project: Path, feature: str, ticket: str, progress: Progress) -> Path | None:
    """Fichier que l'agent de review de la phase courante doit écrire.

    Numéroté d'après les passages déjà commités, pas d'après le compteur de
    blocages : une review propre compte aussi (écart 13 du projet d'essai).
    """
    n = review_number(project, feature, ticket, progress)
    if progress.phase == "review":
        return reviews_dir(project, feature) / f"{ticket}-{n}.md"
    if progress.phase == "security-review":
        return reviews_dir(project, feature) / f"{ticket}-security-{n}.md"
    return None


def review_number(project: Path, feature: str, ticket: str, progress: Progress) -> int:
    """Numéro du prochain passage de review (ou de sécurité) du ticket.

    Passages déjà commités, au moins égal au compteur de blocages : chaque
    review bloquante est aussi un passage.
    """
    if progress.phase == "review":
        prefix, blocked = "review-", progress.review_cycles
    elif progress.phase == "security-review":
        prefix, blocked = "security-", progress.security_cycles
    else:
        return 0
    done = sum(
        1 for _, ph in gitops.factory_commits(project, feature, ticket) if ph.startswith(prefix)
    )
    return max(done, blocked) + 1


def parse_review(path: Path) -> Review:
    text = path.read_text(encoding="utf-8")
    status = _STATUS.search(text)
    if not status or status.group(1) not in VERDICTS:
        raise ReviewFormatError(f"{path.name} : ligne « Status: clean|blocking » absente")
    defects: list[Defect] = []
    section = ""
    for line in text.splitlines():
        heading = _SECTION.match(line)
        if heading:
            section = heading.group(1)
            continue
        match = _DEFECT.match(line)
        if match:
            severity, category, tests, body = match.groups()
            defects.append(
                Defect(severity, (category or "").strip(), tests is not None, body, section)
            )
    review = Review(status.group(1), defects)
    if review.status == "clean" and review.blocking:
        raise ReviewFormatError(
            f"{path.name} : Status clean alors que {len(review.blocking)} défaut(s) sont bloquants"
        )
    if review.status == "blocking" and not review.blocking:
        raise ReviewFormatError(f"{path.name} : Status blocking sans aucun défaut [blocking]")
    return review


def review_ticket(path: Path) -> str | None:
    """Ticket d'un fichier de review par passage (01-2.md, 01-security-1.md)."""
    match = _REVIEW_FILE.match(path.name)
    return match.group(1) if match else None


_QA_STATUS = ("pass", "fail")


def expected_feature_file(
    project: Path, feature: str, phase: str, state: FeatureState
) -> Path | None:
    """Fichier attendu d'une phase de fonctionnalité (None pour l'intégration)."""
    fdir = project / "docs" / "features" / feature
    if phase == "final-security":
        n = state.final_cycles + 1
        return reviews_dir(project, feature) / (
            "final-security.md" if n == 1 else f"final-security-{n}.md"
        )
    if phase == "final-review":
        n = state.final_cycles + 1
        return reviews_dir(project, feature) / (
            "final-review.md" if n == 1 else f"final-review-{n}.md"
        )
    if phase == "acceptance":
        n = state.qa_cycles + 1
        return fdir / ("qa-report.md" if n == 1 else f"qa-report-{n}.md")
    if phase == "integration":
        n = state.integration_cycles + 1
        return fdir / ("integration-report.md" if n == 1 else f"integration-report-{n}.md")
    return None


def parse_qa(path: Path) -> str:
    status = _STATUS.search(path.read_text(encoding="utf-8"))
    if not status or status.group(1) not in _QA_STATUS:
        raise ReviewFormatError(f"{path.name} : ligne « Status: pass|fail » absente")
    return status.group(1)


def parse_integration(path: Path) -> str:
    status = _STATUS.search(path.read_text(encoding="utf-8"))
    if not status or status.group(1) not in ("ready", "blocked"):
        raise ReviewFormatError(f"{path.name} : ligne « Status: ready|blocked » absente")
    return status.group(1)
