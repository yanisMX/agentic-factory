"""Plugin pytest de l'usine : issue de chaque test et marqueur factory_green_ok.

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
MARKER = "factory_green_ok"
_EXC = re.compile(r"^E\s+([A-Za-z_][\w.]*(?:Error|Exception|Exit|Interrupt))\b", re.M)

_results: dict[str, dict[str, object]] = {}
_markers: dict[str, dict[str, object]] = {}


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers", f"{MARKER}(reason): test nouveau vert d'avance, avec justification"
    )


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        marker = item.get_closest_marker(MARKER)
        if marker is not None:
            reason = marker.kwargs.get("reason")
            _markers[item.nodeid] = {"reason": reason if isinstance(reason, str) else None}


def pytest_collectreport(report: pytest.CollectReport) -> None:
    if report.failed:
        found = _EXC.findall(report.longreprtext)
        exc = found[-1].rsplit(".", 1)[-1] if found else None
        _results[report.nodeid] = {"outcome": "error", "exc_type": exc}


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    report = yield
    entry = _results.setdefault(item.nodeid, {"outcome": "passed", "exc_type": None})
    if report.failed and entry["outcome"] in ("passed", "skipped"):
        entry["outcome"] = "failed" if report.when == "call" else "error"
        entry["exc_type"] = call.excinfo.typename if call.excinfo is not None else None
    elif report.skipped and entry["outcome"] == "passed":
        entry["outcome"] = "skipped"
    return report


def pytest_sessionfinish(session: pytest.Session) -> None:
    target = os.environ.get(REPORT_ENV)
    if target:
        Path(target).write_text(json.dumps({"results": _results, "markers": _markers}))
