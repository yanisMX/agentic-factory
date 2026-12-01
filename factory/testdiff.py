"""Nouveaux tests ou modifiés, tests inchangés, et issue de chacun."""

from __future__ import annotations

import ast
import json
import re
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from factory import gitops, runner, vitest
from factory.pytest_plugin import REPORT_ENV
from factory.snapshot import DEFAULT_FACTORY_ROOT

DEFAULT_PYTEST = ("uv", "run", "pytest")
_PARAMS = re.compile(r"\[.*\]$")


class TestRunError(Exception):
    """pytest n'a produit aucun rapport exploitable."""

    __test__ = False


@dataclass(frozen=True)
class Outcome:
    outcome: str
    exc_type: str | None = None
    green_ok: bool = False
    green_ok_reason: str | None = None


@dataclass(frozen=True)
class TestDelta:
    __test__ = False  # pas une classe de tests pour pytest

    new_or_changed: set[str] = field(default_factory=set)
    unchanged: set[str] = field(default_factory=set)
    removed: set[str] = field(default_factory=set)
    results: dict[str, Outcome] = field(default_factory=dict)
    unjustified_markers: list[str] = field(default_factory=list)
    touched_files: set[str] = field(default_factory=set)  # fichiers de tests modifiés


def is_test_path(path: str) -> bool:
    """Fichier de test : sous un dossier tests, conftest.py, test_*.py ou *_test.py."""
    p = PurePosixPath(path)
    return (
        "tests" in p.parts
        or p.name == "conftest.py"
        or is_test_file(path)
        or vitest.is_ts_test_file(path)
    )


def is_test_file(path: str) -> bool:
    p = PurePosixPath(path)
    return p.suffix == ".py" and (p.name.startswith("test_") or p.stem.endswith("_test"))


def test_functions(source: str | None) -> dict[str, str] | None:
    """Empreinte AST de chaque test (« fonction » ou « Classe::méthode »).

    L'AST ignore commentaires et mise en forme : un test seulement reformaté
    garde la même empreinte. None si le fichier est absent ou illisible.
    """
    if source is None:
        return None
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    found: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
            "test"
        ):
            found[node.name] = ast.dump(node)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
                    sub.name.startswith("test")
                ):
                    found[f"{node.name}::{sub.name}"] = ast.dump(sub)
    return found


test_functions.__test__ = False  # type: ignore[attr-defined]


def classify_tests(
    project: Path,
    base_ref: str,
    pytest_cmd: Sequence[str] = DEFAULT_PYTEST,
    vitest_cmd: Sequence[str] | None = None,
) -> TestDelta:
    base_files = {p for p in gitops.files_at(project, base_ref) if is_test_file(p)}
    current_files = {p for p in gitops.worktree_files(project) if is_test_file(p)}
    base_src = {p: gitops.show(project, base_ref, p) for p in base_files}
    current_src = {p: (project / p).read_text(errors="replace") for p in current_files}
    base_fns = {p: test_functions(src) for p, src in base_src.items()}
    current_fns = {p: test_functions(src) for p, src in current_src.items()}

    raw = _run_pytest(project, pytest_cmd)
    touched = {p for p in current_files if base_src.get(p) != current_src[p]}
    markers: dict[str, dict[str, object]] = raw.get("markers", {})
    delta = TestDelta(touched_files=touched)
    for nodeid, entry in raw.get("results", {}).items():
        mark = markers.get(nodeid)
        reason = mark.get("reason") if mark else None
        delta.results[nodeid] = Outcome(
            outcome=str(entry.get("outcome")),
            exc_type=_str_or_none(entry.get("exc_type")),
            green_ok=mark is not None,
            green_ok_reason=reason if isinstance(reason, str) else None,
        )
        if mark is not None and not reason:
            delta.unjustified_markers.append(nodeid)
        if _is_new_or_changed(nodeid, base_src, current_src, base_fns, current_fns):
            delta.new_or_changed.add(nodeid)
        else:
            delta.unchanged.add(nodeid)

    for path, fns in base_fns.items():
        now = current_fns.get(path)
        if fns is None or (now is None and path in current_files):
            continue  # fichier illisible : on ne conclut pas à une suppression
        for qual in fns:
            if now is None or qual not in now:
                delta.removed.add(f"{path}::{qual}")
    _add_vitest(project, base_ref, delta, vitest_cmd)
    delta.unjustified_markers.sort()
    return delta


def _add_vitest(
    project: Path, base_ref: str, delta: TestDelta, vitest_cmd: Sequence[str] | None
) -> None:
    """Tests Vitest : issue, nouveau ou inchangé, supprimé ; rien sans package.json vitest."""
    directories = vitest.vitest_dirs(project)
    if not directories:
        return
    base_files = {p for p in gitops.files_at(project, base_ref) if vitest.is_ts_test_file(p)}
    current_files = {p for p in gitops.worktree_files(project) if vitest.is_ts_test_file(p)}
    base_src = {p: gitops.show(project, base_ref, p) for p in base_files}
    current_src = {p: (project / p).read_text(errors="replace") for p in current_files}
    base_fns = {p: vitest.ts_test_functions(src) for p, src in base_src.items()}
    delta.touched_files.update(p for p in current_files if base_src.get(p) != current_src[p])
    current_fns = {p: vitest.ts_test_functions(src) for p, src in current_src.items()}
    for directory in directories:
        try:
            results = vitest.run_vitest(project, directory, vitest_cmd)
        except vitest.VitestRunError as exc:
            raise TestRunError(str(exc)) from exc
        for nodeid, result in results.items():
            delta.results[nodeid] = Outcome(
                outcome=result.outcome,
                exc_type=result.exc_type,
                green_ok=result.green_ok,
                green_ok_reason=result.green_ok_reason,
            )
            if result.green_ok and not result.green_ok_reason:
                delta.unjustified_markers.append(nodeid)
            if "::" not in nodeid:
                changed = base_src.get(nodeid) != current_src.get(nodeid)
            else:
                path, name = nodeid.split("::", 1)
                before = (base_fns.get(path) or {}).get(name)
                after = (current_fns.get(path) or {}).get(name)
                # Fichier identique à la référence : aucun test nouveau, même
                # si son titre est dynamique (`it.each`) et donc non reconnu.
                same_file = path in base_src and base_src[path] == current_src.get(path)
                changed = not same_file and (before is None or before != after)
            (delta.new_or_changed if changed else delta.unchanged).add(nodeid)
    for path, fns in base_fns.items():
        now = current_fns.get(path)
        if fns is None or (now is None and path in current_files):
            continue
        for name in fns:
            if now is None or name not in now:
                delta.removed.add(f"{path}::{name}")


def _is_new_or_changed(
    nodeid: str,
    base_src: dict[str, str | None],
    current_src: dict[str, str],
    base_fns: dict[str, dict[str, str] | None],
    current_fns: dict[str, dict[str, str] | None],
) -> bool:
    if "::" not in nodeid:  # erreur de collecte d'un fichier entier
        return base_src.get(nodeid) != current_src.get(nodeid)
    path, qual = nodeid.split("::", 1)
    qual = _PARAMS.sub("", qual)
    before = (base_fns.get(path) or {}).get(qual)
    after = (current_fns.get(path) or {}).get(qual)
    return before is None or before != after


def _run_pytest(
    project: Path, pytest_cmd: Sequence[str]
) -> dict[str, dict[str, dict[str, object]]]:
    with tempfile.TemporaryDirectory(prefix="factory-pytest-") as tmp:
        report = Path(tmp) / "report.json"
        env = {REPORT_ENV: str(report), "PYTHONPATH": str(DEFAULT_FACTORY_ROOT)}
        cmd = [*pytest_cmd, "-p", "factory.pytest_plugin", "-q", "-p", "no:cacheprovider"]
        result = runner.run(project, *cmd, "--continue-on-collection-errors", env=env)
        if not report.exists():
            tail = " | ".join(result.output.strip().splitlines()[-5:])
            raise TestRunError(f"pytest n'a pas produit de rapport : {tail}")
        data: dict[str, dict[str, dict[str, object]]] = json.loads(report.read_text())
        return data


def _str_or_none(value: object) -> str | None:
    return value if isinstance(value, str) else None
