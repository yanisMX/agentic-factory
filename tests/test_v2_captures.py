"""v2, ticket 09 : captures d'écran et revue finale en trois sections."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.advance import advance
from factory.cli import main
from factory.next_step import Step, next_step
from factory.shots import SIZES, take_shots
from factory.tickets import load_tickets

E2E = os.environ.get("FACTORY_SITE_E2E") == "1"
FEATURE = Path("docs/features/demo")
SITE_SPEC = (
    "# Spec\n\nStatus: approved\nProfile: light\nInterface: web\n\n## Direction visuelle\n"
    + "".join(f"- {line}\n" for line in ("produit", "caractère", "univers", "moment", "signature"))
)
SECTIONS = (
    "## Code et sécurité\n- [minor] nom flou\n\n"
    "## Interface\n{interface}\n\n"
    "## Accessibilité\n{a11y}\n"
)


def fake_shooter(pages: list[str], sizes: dict[str, tuple[int, int]], out: Path) -> None:
    for page in pages:
        for label in sizes:
            (out / f"{page.strip('/') or 'accueil'}-{label}.png").write_bytes(b"png")


def test_critere_2_le_dossier_des_captures_est_ignore_par_git(
    make_project: ProjectFactory,
) -> None:
    project = make_project(T("01"))
    (project / "web").mkdir()
    (project / "web" / "pages.txt").write_text("/\n/recettes\n")
    shots = take_shots(project, shooter=fake_shooter)
    assert sorted(p.name for p in shots) == [
        "accueil-desktop.png",
        "accueil-mobile.png",
        "recettes-desktop.png",
        "recettes-mobile.png",
    ]
    assert SIZES == {"mobile": (390, 844), "desktop": (1440, 900)}
    assert git(project, "status", "--porcelain") == "?? web/"


@pytest.mark.skipif(not E2E, reason="réseau, npm et Chromium : lancer avec FACTORY_SITE_E2E=1")
def test_critere_1_captures_mobile_et_bureau_d_un_projet_pose(tmp_path: Path) -> None:
    project = tmp_path / "demo"
    project.mkdir()
    assert main(["init", "--site", "demo", "--project", str(project)]) == 0
    for cmd in (
        ("git", "init", "-q"),
        ("npm", "install", "--prefix", "web", "--no-audit", "--no-fund"),
    ):
        subprocess.run(cmd, cwd=project, check=True, capture_output=True)
    assert main(["shots", "--project", str(project)]) == 0
    for label in ("mobile", "desktop"):
        image = project / "shots" / f"accueil-{label}.png"
        assert image.read_bytes()[:4] == b"\x89PNG", label


@pytest.fixture
def site(make_project: ProjectFactory, fake_factory: Path) -> Path:
    project = make_project(T("01", status="done"))
    (project / FEATURE / "spec.md").write_text(SITE_SPEC)
    (project / FEATURE / "state.json").write_text('{"mockup": "done"}')
    (project / "Makefile").write_text("check:\n\t@true\n")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "site")
    step = next_step(project, "demo", factory_root=fake_factory)
    assert isinstance(step, Step) and step.phase == "final-review", step
    return project


def final_review(project: Path, text: str) -> None:
    path = project / FEATURE / "reviews" / "final-review.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_critere_3_une_revue_finale_sans_section_accessibilite_est_refusee(
    site: Path, fake_factory: Path
) -> None:
    final_review(
        site,
        "Status: clean\n\n## Code et sécurité\n- [minor] nom\n\n## Interface\n- [minor] marge\n",
    )
    result = advance(site, "demo", "final", factory_root=fake_factory)
    assert not result.ok
    assert any("Accessibilité" in reason for reason in result.reasons), result.reasons


def test_critere_3_une_revue_finale_complete_est_acceptee(site: Path, fake_factory: Path) -> None:
    final_review(site, "Status: clean\n\n" + SECTIONS.format(interface="- [minor] x", a11y="Rien."))
    result = advance(site, "demo", "final", factory_root=fake_factory)
    assert result.ok and result.phase == "done", result.reasons


def test_critere_4_un_bloquant_d_interface_ou_d_accessibilite_mene_au_ticket_groupe(
    site: Path, fake_factory: Path
) -> None:
    final_review(
        site,
        "Status: blocking\n\n"
        + SECTIONS.format(
            interface="- [blocking] dégradé violet sur le titre",
            a11y="- [blocking] bouton sans focus visible",
        ),
    )
    result = advance(site, "demo", "final", factory_root=fake_factory)
    assert result.ok, result.reasons
    tickets = {t.num: t for t in load_tickets(site / FEATURE)}
    text = tickets["02"].path.read_text()
    assert "dégradé violet sur le titre" in text and "bouton sans focus visible" in text
    assert tickets["02"].status == "ready"
