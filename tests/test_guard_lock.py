"""Ticket 47 — un garde à la fois par projet."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

from factory import guards
from factory.guards import GuardContext, Verdict


def _ctx(project: Path) -> GuardContext:
    return GuardContext(project, "demo", "01", "factory-reviewer", project)


@pytest.fixture
def quick_check(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []

    def fake_common(ctx: GuardContext) -> Verdict:
        calls.append(str(ctx.project))
        return Verdict(True)

    monkeypatch.setattr("factory.guards.common.check_common", fake_common)
    monkeypatch.setattr("factory.guards.read_only.check_read_only", lambda ctx: Verdict(True))
    return calls


def _run_in_thread(project: Path) -> threading.Thread:
    thread = threading.Thread(target=guards.check, args=("factory-reviewer", _ctx(project)))
    thread.start()
    return thread


def test_un_garde_attend_que_le_verrou_du_projet_soit_rendu(
    tmp_path: Path, quick_check: list[str]
) -> None:
    with guards.project_lock(tmp_path):
        thread = _run_in_thread(tmp_path)
        time.sleep(0.3)
        assert thread.is_alive(), "le garde n'a pas attendu le verrou du projet"
        assert quick_check == []
    thread.join(timeout=5)
    assert not thread.is_alive()
    assert quick_check == [str(tmp_path)]


def test_deux_projets_ne_s_attendent_pas(tmp_path: Path, quick_check: list[str]) -> None:
    one, two = tmp_path / "un", tmp_path / "deux"
    one.mkdir()
    two.mkdir()
    with guards.project_lock(one):
        thread = _run_in_thread(two)
        thread.join(timeout=5)
        assert not thread.is_alive()
    assert quick_check == [str(two)]
