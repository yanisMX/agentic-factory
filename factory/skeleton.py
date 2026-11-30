"""Vérification, par analyse syntaxique, des squelettes écrits par le test writer.

Permis (ticket de préparation, allow_types) : en plus, champs de classe,
membres d'énumération, alias de type et constantes sans appel.

Permis : docstring de module, imports (y compris sous `if TYPE_CHECKING:`),
fonctions et méthodes dont le corps est une docstring éventuelle suivie de `...`
ou de `raise NotImplementedError`, classes d'erreur vides, classes ne contenant
que des méthodes squelettes. Seul ce qui est ajouté ou modifié depuis la
référence est jugé.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from factory import gitops
from factory.testdiff import is_test_path
from factory.vitest import TS_SUFFIXES

_OUTER_FENCE = re.compile(r"^````.*?^````", re.M | re.S)  # exemples documentés
_BLOCK = re.compile(r"^```factory-skeleton[ \t]*\n(.*?)^```", re.M | re.S)
_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def declared_skeletons(project: Path, feature: str) -> list[str]:
    """Chemins listés dans le bloc factory-skeleton de l'architecture de la fonctionnalité."""
    archi = project / "docs" / "features" / feature / "architecture.md"
    if not archi.exists():
        return []
    text = _OUTER_FENCE.sub("", archi.read_text(encoding="utf-8"))
    paths: list[str] = []
    for block in _BLOCK.findall(text):
        for line in block.splitlines():
            line = line.strip()
            if line and not line.startswith("#") and line not in paths:
                paths.append(line)
    return paths


def skeleton_violations(
    project: Path, feature: str, base_ref: str, allow_types: bool = False
) -> list[str]:
    """Écarts du code source modifié depuis base_ref par rapport aux règles des squelettes."""
    declared = set(declared_skeletons(project, feature))
    found: list[str] = []
    for path in gitops.changed_since(project, base_ref):
        if is_test_path(path):
            continue
        if path not in declared:
            found.append(f"{path} : hors des tests et des squelettes déclarés")
            continue
        current = project / path
        if not current.exists():
            found.append(f"{path} : squelette supprimé")
            continue
        if current.suffix in TS_SUFFIXES:
            found.extend(
                f"{path} : {v}"
                for v in ts_skeleton_violations(
                    current.read_text(encoding="utf-8"), gitops.show(project, base_ref, path)
                )
            )
            continue
        try:
            tree = ast.parse(current.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            found.append(f"{path} : erreur de syntaxe ligne {exc.lineno}")
            continue
        found.extend(
            f"{path} : {v}"
            for v in _judge(tree, _parse(gitops.show(project, base_ref, path)), allow_types)
        )
    return found


def _parse(source: str | None) -> ast.Module:
    if source is None:
        return ast.Module(body=[], type_ignores=[])
    try:
        return ast.parse(source)
    except SyntaxError:
        return ast.Module(body=[], type_ignores=[])


def _judge(tree: ast.Module, base: ast.Module, allow_types: bool = False) -> list[str]:
    base_top = {ast.dump(n) for n in base.body}
    base_members = {
        n.name: {ast.dump(m) for m in n.body} for n in base.body if isinstance(n, ast.ClassDef)
    }
    found: list[str] = []
    for index, node in enumerate(tree.body):
        if index == 0 and _is_docstring(node):
            continue
        if _is_import(node) or ast.dump(node) in base_top:
            continue
        if isinstance(node, _FUNCTIONS):
            if not _is_skeleton_body(node.body):
                found.append(f"fonction {node.name} : corps autre que `...` ou NotImplementedError")
        elif isinstance(node, ast.ClassDef):
            found.extend(_judge_class(node, base_members.get(node.name, set()), allow_types))
        elif allow_types and _is_declaration(node):
            continue
        else:
            found.append(
                f"ligne {node.lineno} : instruction de module interdite "
                "(constante, alias ou effet de bord)"
            )
    return found


def _judge_class(
    node: ast.ClassDef, base_members: set[str], allow_types: bool = False
) -> list[str]:
    found: list[str] = []
    for index, member in enumerate(node.body):
        if (index == 0 and _is_docstring(member)) or _is_placeholder(member):
            continue
        if ast.dump(member) in base_members:
            continue
        if isinstance(member, _FUNCTIONS):
            if not _is_skeleton_body(member.body):
                found.append(
                    f"méthode {node.name}.{member.name} : corps autre que `...` "
                    "ou NotImplementedError"
                )
        elif allow_types and isinstance(member, (ast.Assign, ast.AnnAssign)):
            continue  # champ de classe de données ou membre d'énumération
        else:
            found.append(
                f"classe {node.name} ligne {member.lineno} : champ, énumération ou "
                "instruction interdits dans un squelette"
            )
    return found


def _is_docstring(node: ast.stmt) -> bool:
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def _is_placeholder(node: ast.stmt) -> bool:
    """`...` ou `pass` dans le corps d'une classe vide."""
    return isinstance(node, ast.Pass) or (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and node.value.value is Ellipsis
    )


def _is_import(node: ast.stmt) -> bool:
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return True
    if isinstance(node, ast.If) and not node.orelse:
        test = node.test
        name = test.id if isinstance(test, ast.Name) else getattr(test, "attr", None)
        return name == "TYPE_CHECKING" and all(_is_import(n) for n in node.body)
    return False


def _is_skeleton_body(body: list[ast.stmt]) -> bool:
    rest = body[1:] if body and _is_docstring(body[0]) else body
    if len(rest) != 1:
        return False
    stmt = rest[0]
    if isinstance(stmt, ast.Expr):
        return isinstance(stmt.value, ast.Constant) and stmt.value.value is Ellipsis
    if isinstance(stmt, ast.Raise) and stmt.cause is None and stmt.exc is not None:
        exc = stmt.exc.func if isinstance(stmt.exc, ast.Call) else stmt.exc
        return isinstance(exc, ast.Name) and exc.id == "NotImplementedError"
    return False


def _is_declaration(node: ast.stmt) -> bool:
    """Alias de type ou constante sans calcul : aucun appel dans la valeur."""
    if not isinstance(node, (ast.Assign, ast.AnnAssign, ast.TypeAlias)):
        return False
    value = node.value
    return value is None or not any(isinstance(n, ast.Call) for n in ast.walk(value))


# Squelettes TypeScript (ticket 41) : lecture par lignes, sans analyse syntaxique.
_TS_COMMENT = re.compile(r"//.*$|/\*.*?\*/")
_TS_ALLOWED = [
    re.compile(p)
    for p in (
        r"^import\b.*;?$",
        r"^export\s*(\*|\{).*;?$",
        r"^(export\s+)?(default\s+)?(async\s+)?function\s+\w+\s*(<[^>]*>)?\(.*\)"
        r"\s*(:\s*[^{]+)?\{$",
        r"^(export\s+)?const\s+\w+\s*(:\s*[^=]+)?=\s*(async\s*)?(<[^>]*>)?\(.*\)"
        r"\s*(:\s*[^=]+)?=>\s*\{$",
        r"^throw new Error\((['\"])not implemented\1\);?$",
        r"^\}\)?;?$",
        r"^(export\s+)?class\s+\w+\s+extends\s+Error\s*\{\s*\}$",
    )
]
_TS_TYPE_START = re.compile(r"^(export\s+)?(declare\s+)?(interface|type|enum)\b")


def ts_skeleton_violations(source: str, base: str | None) -> list[str]:
    """Lignes interdites d'un squelette TypeScript ; les lignes déjà dans la référence passent.

    Permis : imports et réexports, types (`interface`, `type`, `enum`), signatures de
    fonction sur une ligne dont le corps est `throw new Error("not implemented")`,
    classes d'erreur vides.
    """
    known = {line.strip() for line in (base or "").splitlines()}
    found: list[str] = []
    depth = 0  # profondeur d'accolades dans un bloc de type
    for number, raw in enumerate(source.splitlines(), start=1):
        line = _TS_COMMENT.sub("", raw).strip()
        if not line:
            continue
        if depth > 0 or _TS_TYPE_START.match(line):
            depth += line.count("{") - line.count("}")
            depth = max(depth, 0)
            continue
        if raw.strip() in known or any(p.match(line) for p in _TS_ALLOWED):
            continue
        found.append(f"ligne {number} : instruction interdite dans un squelette TypeScript")
    return found
