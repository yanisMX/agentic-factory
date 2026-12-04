"""v2, ticket 01 : format de revue minimal."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import ProjectFactory, T

from factory.cli import main
from factory.reviews import ReviewFormatError, parse_review
from factory.stats import blocking_defects


def _review(tmp_path: Path, text: str, name: str = "01-1.md") -> Path:
    path = tmp_path / name
    path.write_text(text)
    return path


def test_critere_1_une_revue_minimale_est_lue(tmp_path: Path) -> None:
    review = parse_review(
        _review(
            tmp_path,
            "Status: blocking\n\n- [blocking] la route accepte un id négatif\n"
            "- [minor] nom de variable peu clair\n",
        )
    )
    assert review.status == "blocking"
    assert [(d.severity, d.text) for d in review.defects] == [
        ("blocking", "la route accepte un id négatif"),
        ("minor", "nom de variable peu clair"),
    ]


@pytest.mark.parametrize(
    "text",
    ["Status: clean\n\n- [blocking] bug\n", "Status: blocking\n\n- [minor] détail\n"],
)
def test_critere_2_un_statut_incoherent_est_refuse(tmp_path: Path, text: str) -> None:
    with pytest.raises(ReviewFormatError):
        parse_review(_review(tmp_path, text))


def test_critere_3_une_revue_v1_est_encore_lue(tmp_path: Path) -> None:
    review = parse_review(
        _review(tmp_path, "Status: blocking\n\n- [blocking] [bug] [tests] le test est faux\n")
    )
    (defect,) = review.defects
    assert (defect.category, defect.targets_tests, defect.text) == ("bug", True, "le test est faux")


def test_critere_4_stats_compte_les_bloquants_par_revue(
    make_project: ProjectFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    project = make_project(T("01"))
    reviews = project / "docs" / "features" / "demo" / "reviews"
    reviews.mkdir()
    (reviews / "final-review.md").write_text(
        "Status: blocking\n\n- [blocking] un\n- [blocking] deux\n- [minor] trois\n"
    )
    assert blocking_defects(project, "demo").by_review == {"final-review.md": 2}
    assert main(["stats", "demo", "--project", str(project)]) == 0
    assert "final-review.md : 2" in capsys.readouterr().out
