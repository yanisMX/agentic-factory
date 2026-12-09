"""Adaptateur des hooks Claude Code : modes stop et pre-bash.

Lit le JSON de Claude Code sur l'entrée standard. Code 2 = refus, raisons sur
la sortie d'erreur (transmises à l'agent) ; code 0 = accepté. En cas de doute
(JSON illisible, dépôt introuvable), le hook refuse.

Le filtre pre-bash est une prévention, contournable par construction ; la
garantie reste le garde-fou rejoué par advance.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import cast

from factory import gitops, tools
from factory.guards import build_context, check
from factory.snapshot import DEFAULT_FACTORY_ROOT
from factory.tools.base import HookDeclarations

REFUSE = 2
FORBIDDEN_GIT = {
    "commit": "les commits sont créés par factory advance",
    "commit-tree": "les commits sont créés par factory advance",
    "reset": "l'historique et l'index appartiennent à l'usine",
    "stash": "la pile de stash est surveillée par le garde-fou",
    "rebase": "l'historique appartient à l'usine",
    "merge": "l'intégration est faite par l'intégrateur, via advance",
    "push": "le push relève de l'humain",
    "cherry-pick": "les commits sont créés par factory advance",
    "revert": "les commits sont créés par factory advance",
    "am": "les commits sont créés par factory advance",
    "update-ref": "les références appartiennent à l'usine",
    "notes": "l'usage des passages est écrit par factory usage",
    "switch": "la branche est fixée pour tout le passage",
}
_GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}
_SEPARATORS = re.compile(r"&&|\|\||[;|&\n()`]|\$\(")
_MAX_DEPTH = 3


def main(argv: Sequence[str] | None = None, stdin: str | None = None) -> int:
    parser = argparse.ArgumentParser(prog="factory-hook")
    parser.add_argument("mode", choices=["stop", "pre-bash"])
    parser.add_argument("agent")
    parser.add_argument("--tool", choices=["claude-code", "codex", "agy"], default="claude-code")
    parser.add_argument("--factory-root", type=Path, default=DEFAULT_FACTORY_ROOT)
    args = parser.parse_args(argv)
    raw = sys.stdin.read() if stdin is None else stdin
    if args.mode == "pre-bash" and args.tool != "claude-code":
        return _pre_bash_tool(args.tool, raw)
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("objet JSON attendu")
    except ValueError as exc:
        return _refuse([f"entrée du hook illisible ({exc}) : refus par précaution"])
    if args.mode == "pre-bash":
        return _pre_bash(payload)
    return _stop(args.agent, payload, args.factory_root.resolve())


def _refuse(reasons: list[str], header: str = "Refusé par l'usine :") -> int:
    lines = [header, *(f"- {r}" for r in reasons)]
    print("\n".join(lines), file=sys.stderr)
    return REFUSE


def _stop(agent: str, payload: dict[str, object], factory_root: Path) -> int:
    cwd = payload.get("cwd")
    if not isinstance(cwd, str):
        return _refuse(["champ cwd absent de l'entrée du hook"])
    try:
        project = Path(gitops.git(Path(cwd), "rev-parse", "--show-toplevel"))
    except (gitops.GitError, OSError):
        return _refuse([f"{cwd} n'est pas dans un dépôt Git"])
    current = gitops.git_dir(project) / "factory" / "current.json"
    if not current.exists():
        return _refuse(["aucun passage en cours (current.json absent) : lancer factory next"])
    try:
        data = json.loads(current.read_text())
        feature, ticket, expected = str(data["feature"]), str(data["ticket"]), str(data["agent"])
    except (ValueError, KeyError):
        return _refuse(["current.json illisible : relancer factory next"])
    agent_type = payload.get("agent_type", agent)
    if agent != expected or agent_type != expected:
        return _refuse(
            [f"le passage en cours est celui de {expected} ; {agent_type} ne peut pas le clore"]
        )
    verdict = check(agent, build_context(project, feature, ticket, agent, factory_root))
    if verdict.ok:
        return 0
    return _refuse(
        [*verdict.reasons, "corrige ces points avant de terminer ; ne contourne pas le garde-fou"],
        header=f"Garde-fou de {agent} sur {feature}/{ticket} : refusé.",
    )


def _declared(tool: str) -> HookDeclarations:
    return cast(HookDeclarations, tools.ADAPTERS[tool])


def _is_shell_tool(tool: str, payload: dict[str, object]) -> bool:
    """Outil shell déclaré par l'adaptateur ; une autre valeur n'est pas une commande (C18)."""
    shell = _declared(tool).shell_tool_name
    call = payload.get("toolCall")  # agy ; les autres outils donnent `tool_name`
    name = call.get("name") if isinstance(call, dict) else payload.get("tool_name", call)
    return not isinstance(name, str) or name == shell  # doute : outil shell


def _pre_bash_tool(tool: str, raw: str) -> int:
    """Filtre d'un outil délégué, dans la forme de refus de cet outil (ticket 09)."""
    adapter = tools.ADAPTERS[tool]
    if _declared(tool).requires_delegate_env and not os.environ.get("FACTORY_DELEGATE"):
        return 0  # hors de l'usine : ne gêne pas les sessions de l'utilisateur
    reasons: list[str]
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("objet JSON attendu")
        command = adapter.hook_command(payload)
        if command is None:
            reasons = (
                ["commande shell absente de l'entrée du hook"]
                if _is_shell_tool(tool, payload)
                else []
            )
        else:
            reasons = command_violations(command)
    except (ValueError, RecursionError) as exc:
        reasons = [f"entrée du hook illisible ({exc}) : refus par précaution"]
    if not reasons:
        return 0
    reply = adapter.hook_reply(reasons)
    print(reply.stdout, end="")
    print(reply.stderr, end="", file=sys.stderr)
    return reply.code


def _pre_bash(payload: dict[str, object]) -> int:
    tool_input = payload.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else None
    if not isinstance(command, str):
        return _refuse(["commande Bash absente de l'entrée du hook"])
    reasons = command_violations(command)
    return _refuse(reasons, header="Commande refusée par l'usine :") if reasons else 0


def command_violations(command: str, depth: int = 0) -> list[str]:
    """Raisons de refuser une commande shell : Git interdit ou accès à .git/."""
    if depth > _MAX_DEPTH:
        return ["commande trop imbriquée pour être vérifiée"]
    reasons: list[str] = []
    for segment in _SEPARATORS.split(command):
        try:
            tokens = shlex.split(segment)
        except ValueError:
            tokens = segment.split()
        for token in tokens:
            if _touches_git_dir(token):
                reasons.append(f"{token} : le dossier .git est réservé à l'usine")
            elif any(c.isspace() for c in token.strip()):
                reasons.extend(command_violations(token, depth + 1))
        reasons.extend(_git_violations(tokens))
    return list(dict.fromkeys(reasons))


def _touches_git_dir(token: str) -> bool:
    return ".git/" in token or token in (".git", ">.git") or token.endswith("/.git")


def _git_violations(tokens: list[str]) -> list[str]:
    reasons = []
    for i, token in enumerate(tokens):
        if PurePosixPath(token).name != "git":
            continue
        sub, rest = _subcommand(tokens[i + 1 :])
        if sub in FORBIDDEN_GIT:
            reasons.append(f"git {sub} : {FORBIDDEN_GIT[sub]}")
        elif sub == "checkout" and "--" not in rest:
            reasons.append(
                "git checkout de branche : la branche est fixée ; pour restaurer un fichier, "
                "utiliser git restore <fichier> ou git checkout -- <fichier>"
            )
    return reasons


def _subcommand(args: list[str]) -> tuple[str | None, list[str]]:
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in _GIT_OPTIONS_WITH_VALUE:
            i += 2
        elif arg.startswith("-"):
            i += 1
        else:
            return arg, args[i + 1 :]
    return None, []


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], sys.stdin.read()))
