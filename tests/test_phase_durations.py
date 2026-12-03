"""Ticket 55 : durée réelle des phases, lue dans les dates des commits d'advance."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from conftest import ProjectFactory, T

from factory.cli import main
from factory.stats import phase_durations


def _pass_at(project: Path, clock: str, phase: str, feature: str = "demo", extra: str = "") -> None:
    message = (
        f"factory(01): {phase}\n\nFactory-Agent: factory-developer\nFactory-Ticket: 01\n"
        f"Factory-Phase: {phase}\nFactory-Feature: {feature}\n{extra}"
    )
    date = f"2026-12-03T{clock}:00+01:00"
    env = {**os.environ, "GIT_COMMITTER_DATE": date, "GIT_AUTHOR_DATE": date}
    subprocess.run(
        ["git", "commit", "-q", "--allow-empty", "-m", message], cwd=project, env=env, check=True
    )


def test_la_duree_va_du_passage_precedent_au_commit(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    _pass_at(project, "10:00", "red")
    _pass_at(project, "10:05", "green")
    _pass_at(project, "10:25", "review")
    stats = phase_durations(project, "demo")
    assert stats["red"].durations == [] and stats["red"].unknown == 1
    assert stats["green"].durations == [300]
    assert stats["review"].durations == [1200]


def test_mediane_et_maximum_d_une_phase(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    _pass_at(project, "08:00", "ready")
    _pass_at(project, "08:05", "red")
    _pass_at(project, "08:20", "red")
    _pass_at(project, "10:20", "red")
    row = phase_durations(project, "demo")["red"]
    assert (row.median, row.maximum) == (900, 7200)


def test_un_temps_agent_absent_est_inconnu(make_project: ProjectFactory) -> None:
    project = make_project(T("01"))
    _pass_at(project, "10:00", "red", extra="Factory-Duration-Ms: 4000\n")
    _pass_at(project, "10:05", "red")
    row = phase_durations(project, "demo")["red"]
    assert (row.agent_ms, row.unknown_agent) == (4000, 1)


def test_un_commit_d_une_autre_fonctionnalite_n_est_pas_un_precedent(
    make_project: ProjectFactory,
) -> None:
    project = make_project(T("01"))
    _pass_at(project, "10:00", "red")
    _pass_at(project, "10:03", "red", feature="autre")
    _pass_at(project, "10:05", "green")
    assert phase_durations(project, "demo")["green"].durations == [300]


def test_stats_sans_passage_dit_aucun_passage(
    make_project: ProjectFactory, capsys: pytest.CaptureFixture[str]
) -> None:
    project = make_project(T("01"))
    assert main(["stats", "demo", "--project", str(project)]) == 0
    out = capsys.readouterr().out
    assert "Durée par phase" in out
    assert "aucun passage" in out
