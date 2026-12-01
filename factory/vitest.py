"""Tests Vitest d'un projet : où les lancer, issue de chaque test, empreinte de chaque test.

Le garde lance Vitest seulement si un `package.json` du projet déclare `vitest`.
Identifiant d'un test : `<chemin du fichier>::<describe> > ... > <titre>`.
Le marqueur « vert d'avance » est la méta `factory_green_ok` du test (sa raison).
"""

from __future__ import annotations

import json
import re
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from factory import gitops, runner

MARKER = "factory_green_ok"
TS_SUFFIXES = (".ts", ".tsx", ".js", ".jsx", ".mts", ".cts")
_TEST_NAME = re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$")
_EXC = re.compile(r"^\s*([A-Za-z_][\w.]*(?:Error|Exception))\b")
_NOT_IMPLEMENTED = re.compile(r"^\s*Error: not implemented\b")
# Testing Library : Vitest écrit `Error: Unable to find …`, pas le nom de la classe.
_NOT_FOUND = re.compile(r"^\s*Error: Unable to find\b")
# jest-dom : un matcher en échec s'écrit `Error: expect(…)…`, parfois en couleurs ANSI.
_EXPECT = re.compile(r"^\s*Error: expect\(")
_ANSI = re.compile(r"\x1b\[[0-9;]*m")
_CALL = re.compile(r"^(\s*)(describe|it|test)(?:\.\w+)*\(\s*(['\"`])(.*?)(?<!\\)\3")
_SKIPPED = {"skipped", "pending", "todo", "disabled"}


class VitestRunError(Exception):
    """Vitest n'a produit aucun rapport exploitable."""


@dataclass(frozen=True)
class VitestResult:
    outcome: str
    exc_type: str | None
    green_ok: bool
    green_ok_reason: str | None


def is_ts_test_file(path: str) -> bool:
    return _TEST_NAME.search(PurePosixPath(path).name) is not None


def vitest_dirs(project: Path) -> list[Path]:
    """Dossiers dont le `package.json` déclare vitest (hors node_modules)."""
    found: list[Path] = []
    for rel in gitops.worktree_files(project):
        p = PurePosixPath(rel)
        if p.name != "package.json" or "node_modules" in p.parts:
            continue
        try:
            data = json.loads((project / rel).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        if "vitest" in deps:
            found.append((project / rel).parent)
    return sorted(found)


def default_command() -> tuple[str, ...]:
    return ("npx", "--no-install", "vitest", "run", "--reporter=json")


def run_vitest(
    project: Path, directory: Path, cmd: Sequence[str] | None = None
) -> dict[str, VitestResult]:
    """Lance Vitest dans `directory` et rend l'issue de chaque test, par identifiant."""
    with tempfile.TemporaryDirectory(prefix="factory-vitest-") as tmp:
        report = Path(tmp) / "report.json"
        full = [*(cmd or default_command()), f"--outputFile={report}"]
        result = runner.run(directory, *full)
        if not report.exists():
            tail = " | ".join(result.output.strip().splitlines()[-5:])
            raise VitestRunError(f"Vitest n'a pas produit de rapport : {tail}")
        data = json.loads(report.read_text(encoding="utf-8"))
    return _results(project, data)


def _results(project: Path, data: dict[str, object]) -> dict[str, VitestResult]:
    out: dict[str, VitestResult] = {}
    files = data.get("testResults", [])
    for file in files if isinstance(files, list) else []:
        rel = _relative(project, str(file.get("name", "")))
        assertions = file.get("assertionResults") or []
        if not assertions and file.get("status") == "failed":
            out[rel] = VitestResult("error", exc_type([str(file.get("message", ""))]), False, None)
            continue
        for item in assertions:
            titles = [*item.get("ancestorTitles", []), item.get("title", "")]
            meta = item.get("meta") or {}
            mark = meta.get(MARKER) if isinstance(meta, dict) else None
            status = str(item.get("status"))
            outcome = "skipped" if status in _SKIPPED else status
            messages = [str(m) for m in item.get("failureMessages") or []]
            out[f"{rel}::{' > '.join(titles)}"] = VitestResult(
                outcome=outcome,
                exc_type=exc_type(messages) if outcome == "failed" else None,
                green_ok=mark is not None,
                green_ok_reason=mark if isinstance(mark, str) and mark else None,
            )
    return out


def exc_type(messages: Sequence[str]) -> str | None:
    """Type d'erreur d'un échec Vitest ; `Error: not implemented` vaut NotImplementedError."""
    if not messages:
        return None
    first = messages[0]
    if _NOT_IMPLEMENTED.match(first):
        return "NotImplementedError"
    if _NOT_FOUND.match(first):
        return "TestingLibraryElementError"
    if _EXPECT.match(_ANSI.sub("", first)):
        return "AssertionError"
    found = _EXC.match(first)
    return found.group(1).rsplit(".", 1)[-1] if found else None


def ts_test_functions(source: str | None) -> dict[str, str] | None:
    """Empreinte de chaque test (`describe > ... > titre`), espaces normalisés.

    Lecture par lignes et par indentation : un titre dynamique n'est pas reconnu,
    et son test compte alors comme nouveau.
    """
    if source is None:
        return None
    lines = source.splitlines()
    calls: list[tuple[int, int, str, str]] = []  # (ligne, indentation, sorte, titre)
    for index, line in enumerate(lines):
        match = _CALL.match(line)
        if match:
            calls.append((index, len(match.group(1)), match.group(2), match.group(4)))
    found: dict[str, str] = {}
    stack: list[tuple[int, str]] = []
    for index, indent, kind, title in calls:
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if kind == "describe":
            stack.append((indent, title))
            continue
        body = " ".join(_call_text(lines, index).split())
        found[" > ".join([*(t for _, t in stack), title])] = body
    return found


def _call_text(lines: list[str], start: int) -> str:
    """Texte de l'appel qui commence à la ligne `start`, jusqu'à sa parenthèse fermante."""
    text = "\n".join(lines[start:])
    depth = 0
    quote = ""
    escaped = False
    for position, char in enumerate(text):
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
            continue
        if char in "'\"`":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return text[: position + 1]
    return text


def _relative(project: Path, name: str) -> str:
    try:
        return Path(name).resolve().relative_to(project.resolve()).as_posix()
    except ValueError:
        return name
