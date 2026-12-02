"""Ticket 48 — un seul make check par passage : le verdict accepté est réutilisé."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from factory import guards
from factory.guards import GuardContext, Verdict

FACTORY = Path(__file__).resolve().parent.parent


def _repo(path: Path) -> Path:
    path.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=path, check=True)
    (path / "a.txt").write_text("un\n")
    subprocess.run(["git", "add", "-A"], cwd=path, check=True)
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "init"],
        cwd=path,
        check=True,
    )
    return path


class Checks:
    """Contrôles simulés : rendent le prochain verdict prévu, sinon un accord, et comptent."""

    def __init__(self) -> None:
        self.planned: list[Verdict] = []
        self.count = 0

    def __call__(self, agent: str, ctx: GuardContext) -> Verdict:
        self.count += 1
        return self.planned.pop(0) if self.planned else Verdict(True)


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> Checks:
    checks = Checks()
    monkeypatch.setattr(guards, "_check", checks)
    return checks


def _ctx(project: Path, ticket: str = "01") -> GuardContext:
    return GuardContext(project, "demo", ticket, "factory-developer", FACTORY)


def test_un_etat_inchange_n_est_controle_qu_une_fois(tmp_path: Path, calls: Checks) -> None:
    project = _repo(tmp_path / "p")
    (project / "b.txt").write_text("travail\n")
    assert guards.check("factory-developer", _ctx(project)).ok
    assert guards.check("factory-developer", _ctx(project)).ok
    assert calls.count == 1


def test_un_fichier_modifie_relance_les_controles(tmp_path: Path, calls: Checks) -> None:
    project = _repo(tmp_path / "p")
    (project / "b.txt").write_text("travail\n")
    guards.check("factory-developer", _ctx(project))
    (project / "b.txt").write_text("travail corrigé\n")
    guards.check("factory-developer", _ctx(project))
    assert calls.count == 2


def test_un_refus_n_est_jamais_reutilise(tmp_path: Path, calls: Checks) -> None:
    project = _repo(tmp_path / "p")
    calls.planned.append(Verdict(False, ["rouge"]))
    assert not guards.check("factory-developer", _ctx(project)).ok
    assert guards.check("factory-developer", _ctx(project)).ok
    assert calls.count == 2


def test_un_autre_ticket_relance_les_controles(tmp_path: Path, calls: Checks) -> None:
    project = _repo(tmp_path / "p")
    guards.check("factory-developer", _ctx(project, "01"))
    guards.check("factory-developer", _ctx(project, "02"))
    assert calls.count == 2
