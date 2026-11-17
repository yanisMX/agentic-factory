"""Ticket 21 — init crée l'architecture du socle ; le ticket 00 est un ticket d'outillage."""

from __future__ import annotations

import re
from pathlib import Path

from factory.init import init
from factory.tickets import parse_ticket

SOCLE = Path("docs/features/socle")
FEATURE_SECTIONS = [
    "Plan",
    "Interfaces",
    "Seams",
    "Menaces",
    "Changements d'architecture",
    "Questions ouvertes",
]


def test_init_cree_l_architecture_du_socle(tmp_path: Path) -> None:
    report = init(tmp_path)
    archi = tmp_path / SOCLE / "architecture.md"
    assert archi.is_file()
    assert re.findall(r"^## (.+?)\s*$", archi.read_text(), re.M) == FEATURE_SECTIONS
    assert str(SOCLE / "architecture.md") in report.created


def test_l_architecture_du_socle_n_est_pas_ecrasee(tmp_path: Path) -> None:
    (tmp_path / SOCLE).mkdir(parents=True)
    (tmp_path / SOCLE / "architecture.md").write_text("la mienne\n")
    init(tmp_path)
    assert (tmp_path / SOCLE / "architecture.md").read_text() == "la mienne\n"


def test_le_ticket_00_est_un_ticket_d_outillage(tmp_path: Path) -> None:
    init(tmp_path)
    assert parse_ticket(tmp_path / SOCLE / "tickets" / "00-socle.md").kind == "tooling"


def test_un_ticket_sans_kind_est_un_ticket_de_fonctionnalite(tmp_path: Path) -> None:
    path = tmp_path / "01-x.md"
    path.write_text("# 01: X\n\nStatus: ready\nBlocked by: None\n")
    assert parse_ticket(path).kind == "feature"
