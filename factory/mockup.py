"""Phase maquette (v2, ticket 07) : entre la spec et les tickets, pour un site.

Une spec `Interface: web` déclare un site. Sa section « Direction visuelle » tient en
5 lignes : produit, caractère, univers, moment fort, signature. Le développeur
construit ensuite la maquette (pages React, shadcn/ui, données fictives, sans backend).
Le « oui » de l'utilisateur sur la spec, la maquette et les tickets ouvre les tickets :
spec `Status: approved` et tickets `ready`.
"""

from __future__ import annotations

import re
from pathlib import Path

from factory import journal
from factory.state import load_state, save_state
from factory.tickets import Ticket, load_tickets

MOCKUP = "mockup"
DEVELOPER = "factory-developer"
DIRECTION_LINES = 5
_SECTION = re.compile(r"^##\s+Direction visuelle\s*$", re.M)


def _spec(fdir: Path) -> str:
    path = fdir / "spec.md"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _field(text: str, name: str) -> str:
    match = re.search(rf"^{name}:\s*(.*?)\s*$", text, re.M)
    return match.group(1).lower() if match else ""


def is_site(fdir: Path) -> bool:
    return _field(_spec(fdir), "Interface") == "web"


def direction_problem(fdir: Path) -> str | None:
    """Raison du refus si la section « Direction visuelle » manque ou est incomplète."""
    text = _spec(fdir)
    match = _SECTION.search(text)
    if match is None:
        return "spec.md : section « Direction visuelle » absente (skill frontend-design)"
    rest = text[match.end() :]
    following = re.search(r"^##\s", rest, re.M)
    lines = [
        line
        for line in rest[: following.start() if following else len(rest)].splitlines()
        if line.strip().startswith("- ")
    ]
    if len(lines) < DIRECTION_LINES:
        return (
            f"spec.md : section « Direction visuelle » incomplète ({len(lines)} lignes sur "
            f"{DIRECTION_LINES} : produit, caractère, univers, moment fort, signature)"
        )
    return None


REVIEW_SECTIONS = ("Code et sécurité", "Interface", "Accessibilité")


def missing_review_sections(review: Path) -> list[str]:
    """Sections absentes d'une revue finale de site (v2, ticket 09)."""
    text = review.read_text(encoding="utf-8")
    headings = {m.strip().lower() for m in re.findall(r"^##\s+(.*?)\s*$", text, re.M)}
    return [name for name in REVIEW_SECTIONS if name.lower() not in headings]


def validation_problem(fdir: Path, tickets: list[Ticket]) -> str | None:
    """Raison d'attendre l'utilisateur après la maquette, ou None si tout est validé."""
    if not tickets:
        return "maquette faite : écrire les tickets, puis validation de l'utilisateur"
    if _field(_spec(fdir), "Status") != "approved" or any(t.status == "draft" for t in tickets):
        return (
            "validation de l'utilisateur attendue : spec, maquette et tickets "
            "(spec en approved, tickets en ready)"
        )
    return None


def redo(project: Path, fdir: Path, feature: str, reason: str) -> str | None:
    """Rouvre la maquette refusée à la validation ; rend la raison d'un refus, ou None."""
    if not reason.strip():
        return "raison vide : dis ce que l'utilisateur a refusé dans la maquette"
    if not is_site(fdir):
        return "pas de maquette : la spec n'a pas « Interface: web »"
    if _field(_spec(fdir), "Status") == "approved":
        return "spec en approved : la maquette est validée, elle ne se refait plus ici"
    state = load_state(fdir, load_tickets(fdir))
    if not state.mockup_done:
        return "pas de maquette faite : factory next la demande déjà"
    state.mockup_done = False
    save_state(fdir, state)
    journal.append(
        project, f"{feature}/{MOCKUP}", "validation", f"maquette refusée : {reason}", MOCKUP
    )
    return None
