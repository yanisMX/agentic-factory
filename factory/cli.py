"""Adaptateur ligne de commande de l'usine."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from factory import __version__
from factory.next_step import Step, next_step


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory", description="Usine logicielle agentique.")
    parser.add_argument("--version", action="version", version=f"agentic-factory {__version__}")
    sub = parser.add_subparsers(dest="command")
    nxt = sub.add_parser("next", help="étape suivante d'une fonctionnalité")
    nxt.add_argument("feature")
    nxt.add_argument("--project", type=Path, default=Path.cwd())
    return parser


def _print_next(project: Path, feature: str) -> int:
    result = next_step(project.resolve(), feature)
    if not isinstance(result, Step):
        print(f"Rien à lancer : {result.reason}")
        return 0
    print(f"Ticket {result.ticket} — phase : {result.phase}")
    print(f"→ Lancer : {result.agent}")
    print("→ Lire :")
    for path in result.read:
        print(f"   - {path}")
    if result.red_commit:
        print(f"→ Commit rouge : {result.red_commit}")
    print(f"→ Ensuite : {result.then}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "next":
        return _print_next(args.project, args.feature)
    build_parser().print_help()
    return 0
