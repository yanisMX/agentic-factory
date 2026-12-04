"""v2, ticket 15 : temps entre le « oui » sur la maquette et le déploiement."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from conftest import ProjectFactory, T, git

from factory.cli import main
from factory.next_step import Step, next_step

FEATURE = Path("docs/features/demo")
HEADER = "# Journal du projet\n\n"
YES = (
    "- 2026-12-05 09:10 | claude-code/opus | demo/mockup | ready "
    "| validation : spec, maquette et tickets | ouverts\n"
)
DEPLOY = (
    "- 2026-12-05 10:47 | claude-code/opus | demo/- | - "
    "| déploiement : abc1234 en production | en ligne\n"
)


@pytest.fixture
def project(make_project: ProjectFactory) -> Path:
    return make_project(T("01"))


def write_journal(project: Path, *lines: str) -> None:
    (project / "docs" / "journal.md").write_text(HEADER + "".join(lines))


def stats_out(project: Path, capsys: pytest.CaptureFixture[str]) -> str:
    assert main(["stats", "demo", "--project", str(project)]) == 0
    return capsys.readouterr().out


def test_critere_1_stats_affiche_le_temps_du_oui_au_deploiement(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_journal(project, YES, DEPLOY)
    assert "Du oui sur la maquette au déploiement : 1 h 37 min" in stats_out(project, capsys)


@pytest.mark.parametrize("lines", [(YES,), (DEPLOY,), ()])
def test_critere_2_sans_l_une_des_lignes_la_duree_est_inconnue(
    project: Path, capsys: pytest.CaptureFixture[str], lines: tuple[str, ...]
) -> None:
    write_journal(project, *lines)
    out = stats_out(project, capsys)
    assert "Du oui sur la maquette au déploiement : inconnu" in out
    assert "0 min" not in out


def test_next_ecrit_le_oui_une_seule_fois_quand_il_ouvre_les_tickets(
    make_project: ProjectFactory, fake_factory: Path
) -> None:
    project = make_project(T("01"))
    direction = "".join(f"- {w}\n" for w in ("a", "b", "c", "d", "e"))
    (project / FEATURE / "spec.md").write_text(
        f"# Spec\n\nStatus: approved\nInterface: web\n\n## Direction visuelle\n{direction}"
    )
    (project / FEATURE / "state.json").write_text('{"mockup": "done"}')
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "validé")
    for _ in range(2):
        assert isinstance(next_step(project, "demo", factory_root=fake_factory), Step)
    journal = (project / "docs" / "journal.md").read_text()
    assert journal.count("| validation : ") == 1


@pytest.fixture
def fake_gh(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bin_dir = tmp_path / "fakebin"
    bin_dir.mkdir()
    script = bin_dir / "gh"
    script.write_text(f'#!/usr/bin/env bash\ncat "{bin_dir}/runs.json"\n')
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}:{os.environ['PATH']}")
    return bin_dir


def test_deployed_ecrit_la_ligne_si_le_deploiement_de_head_a_reussi(
    project: Path, fake_gh: Path
) -> None:
    sha = git(project, "rev-parse", "HEAD")
    runs = [{"conclusion": "success", "headSha": sha, "status": "completed"}]
    (fake_gh / "runs.json").write_text(json.dumps(runs))
    assert main(["deployed", "demo", "--project", str(project)]) == 0
    journal = (project / "docs" / "journal.md").read_text()
    assert f"déploiement : {sha[:7]} en production" in journal


@pytest.mark.parametrize(
    "runs",
    [
        [{"conclusion": "failure", "headSha": "HEAD", "status": "completed"}],
        [{"conclusion": "success", "headSha": "0" * 40, "status": "completed"}],
        [],
    ],
)
def test_deployed_refuse_sans_deploiement_reussi_de_head(
    project: Path, fake_gh: Path, runs: list[dict[str, str]]
) -> None:
    sha = git(project, "rev-parse", "HEAD")
    for run in runs:
        run["headSha"] = run["headSha"].replace("HEAD", sha)
    (fake_gh / "runs.json").write_text(json.dumps(runs))
    assert main(["deployed", "demo", "--project", str(project)]) == 1
    journal = project / "docs" / "journal.md"
    assert not journal.exists() or "déploiement :" not in journal.read_text()
