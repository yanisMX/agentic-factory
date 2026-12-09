"""Étape « tests » du développeur : lint vert, et chaque critère du ticket a un test rouge.

v2, ticket 02 : un test rouge peut échouer pour n'importe quelle raison (import
manquant compris) ; un test déjà vert est accepté. Un test couvre le critère que son
nom ou sa docstring cite (« critère N », ou critere_N dans un nom). Un ticket sans
section « Critères » exige seulement au moins un test nouveau rouge. En tests-fix, le
rouge n'est pas exigé : un test de non-régression demandé par une review est vert.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from factory import runner
from factory.guards import GuardContext, Verdict
from factory.testdiff import TestDelta, TestRunError, classify_tests, is_test_path
from factory.tickets import load_tickets

_CITE = re.compile(r"crit[eè]re[\s_-]*(\d+)", re.I)
_SECTION = re.compile(r"^##\s+Crit[eè]res\s*$", re.M | re.I)
_ITEM = re.compile(r"^\s*(\d+)\.\s", re.M)
RED = ("failed", "error")
# En tests-fix, seul un échec d'assertion prouve qu'un helper corrigé a changé l'attendu.
_FIX_RED = ("AssertionError", "NotImplementedError")


def check_test_writer(ctx: GuardContext, phase: str) -> Verdict:
    reasons: list[str] = []
    lint = runner.run(ctx.project, "make", "lint")
    if lint.returncode != 0:
        tail = " | ".join(lint.output.strip().splitlines()[-5:])
        reasons.append(f"make lint est rouge : {tail}")
    try:
        delta = classify_tests(ctx.project, "HEAD", runner.pytest_command(ctx.project))
    except TestRunError as exc:
        return Verdict(False, [*reasons, str(exc)])

    if phase == "tests-fix":
        # Ticket 46 : un helper ou un faux corrigé dans le fichier rend rouges des tests
        # au corps inchangé, pour la bonne raison. L'étape code devra les remettre au vert.
        for nodeid in sorted(delta.unchanged):
            result = delta.results[nodeid]
            touched = nodeid.split("::", 1)[0] in delta.touched_files
            if touched and result.outcome == "failed" and result.exc_type in _FIX_RED:
                delta.unchanged.discard(nodeid)
                delta.new_or_changed.add(nodeid)
    if not delta.new_or_changed:
        reasons.append("aucun test nouveau ou modifié : un passage rouge doit en écrire")
    # En tests-fix, une review peut demander la preuve d'une protection déjà en place :
    # ce test de non-régression est vert. Le rouge n'est donc pas exigé ici ; la review
    # suivante prouve le test par mutation.
    reasons.extend(_criteria_reasons(ctx, delta, require_red=phase != "tests-fix"))
    for nodeid in sorted(delta.new_or_changed):
        result = delta.results[nodeid]
        if result.outcome == "skipped":
            reasons.append(f"{nodeid} : nouveau test ignoré (skip)")
    for nodeid in sorted(delta.unchanged):
        result = delta.results[nodeid]
        if result.outcome in ("failed", "error"):
            reasons.append(f"{nodeid} : test existant cassé ({result.exc_type})")
    if phase == "ready":
        reasons.extend(f"{n} : test existant supprimé" for n in sorted(delta.removed))
    return Verdict(not reasons, reasons)


def ticket_criteria(ctx: GuardContext) -> list[str]:
    """Numéros des critères du ticket (liste numérotée de la section « Critères »)."""
    fdir = ctx.project / "docs" / "features" / ctx.feature
    for ticket in load_tickets(fdir):
        if ticket.num == ctx.ticket:
            text = ticket.path.read_text(encoding="utf-8")
            match = _SECTION.search(text)
            if match is None:
                return []
            rest = text[match.end() :]
            following = re.search(r"^##\s", rest, re.M)
            return _ITEM.findall(rest[: following.start() if following else len(rest)])
    return []


def cited(project: Path, nodeid: str) -> set[str]:
    """Critères cités par le nom ou la docstring d'un test (tout le fichier s'il n'a pas pu
    être collecté)."""
    path, _, name = nodeid.partition("::")
    found = set(_CITE.findall(name))
    file = project / path
    if not file.exists():
        return found
    source = file.read_text(encoding="utf-8", errors="replace")
    if not name:
        return found | set(_CITE.findall(source))
    if file.suffix == ".py":
        found |= _docstring_cites(source, re.sub(r"\[.*\]$", "", name))
    return found


def _docstring_cites(source: str, qual: str) -> set[str]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()
    parts = qual.split("::")
    nodes: list[ast.stmt] = tree.body
    for part in parts:
        node = next(
            (
                n
                for n in nodes
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and n.name == part
            ),
            None,
        )
        if node is None:
            return set()
        nodes = node.body
    doc = ast.get_docstring(node) or ""  # type: ignore[arg-type]
    return set(_CITE.findall(doc))


def _criteria_reasons(ctx: GuardContext, delta: TestDelta, *, require_red: bool) -> list[str]:
    reasons = []
    red = [n for n in sorted(delta.new_or_changed) if delta.results[n].outcome in RED]
    for nodeid in red:
        path = nodeid.partition("::")[0]
        if "::" not in nodeid and not is_test_path(path):
            reasons.append(f"{path} : la suite de tests ne se lance pas")
        if path.endswith("conftest.py"):
            reasons.append(f"{nodeid} : la suite de tests ne se lance pas")
    if not require_red:
        return reasons
    criteria = ticket_criteria(ctx)
    if not criteria:
        if delta.new_or_changed and not red:
            reasons.append("aucun test nouveau rouge : un passage rouge doit en écrire")
        return reasons
    covered: set[str] = set()
    for nodeid in red:
        covered |= cited(ctx.project, nodeid)
    reasons.extend(
        f"critère {num} : aucun test rouge ne le cite (nom ou docstring « critère {num} »)"
        for num in criteria
        if num not in covered
    )
    return reasons
