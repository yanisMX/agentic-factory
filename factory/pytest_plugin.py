"""Plugin pytest de l'usine : issue de chaque test, en série ou avec pytest-xdist.

Chargé par `pytest -p factory.pytest_plugin` ; écrit un rapport JSON dans le
fichier désigné par FACTORY_PYTEST_REPORT.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Generator
from pathlib import Path

import pytest

REPORT_ENV = "FACTORY_PYTEST_REPORT"
_EXC_KEY = "factory_exc_type"
_EXC = re.compile(r"^E\s+([A-Za-z_][\w.]*(?:Error|Exception|Exit|Interrupt))\b", re.M)

_results: dict[str, dict[str, object]] = {}


def pytest_collectreport(report: pytest.CollectReport) -> None:
    if report.failed:
        found = _EXC.findall(report.longreprtext)
        exc = found[-1].rsplit(".", 1)[-1] if found else None
        _results[report.nodeid] = {"outcome": "error", "exc_type": exc}


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    """Côté exécution (worker xdist ou série) : joint le type d'erreur au rapport."""
    report = yield
    if report.failed and call.excinfo is not None:
        report.user_properties.append((_EXC_KEY, call.excinfo.typename))
    return report


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    """Côté contrôleur : les rapports des workers xdist arrivent ici, sérialisés."""
    entry = _results.setdefault(report.nodeid, {"outcome": "passed", "exc_type": None})
    if report.failed and entry["outcome"] in ("passed", "skipped"):
        entry["outcome"] = "failed" if report.when == "call" else "error"
        exc = dict(report.user_properties).get(_EXC_KEY)
        entry["exc_type"] = exc if isinstance(exc, str) else None
    elif report.skipped and entry["outcome"] == "passed":
        entry["outcome"] = "skipped"


def pytest_sessionfinish(session: pytest.Session) -> None:
    if hasattr(session.config, "workerinput"):
        return  # worker xdist : seul le contrôleur écrit le rapport
    target = os.environ.get(REPORT_ENV)
    if target:
        Path(target).write_text(json.dumps({"results": _results}))
