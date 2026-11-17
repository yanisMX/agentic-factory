"""Adaptateur ligne de commande de l'usine."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from factory import __version__
from factory.advance import advance
from factory.guards import GuardContext, check
from factory.next_step import Step, next_step
from factory.snapshot import DEFAULT_FACTORY_ROOT


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory", description="Usine logicielle agentique.")
    parser.add_argument("--version", action="version", version=f"agentic-factory {__version__}")
    sub = parser.add_subparsers(dest="command")
    nxt = sub.add_parser("next", help="étape suivante d'une fonctionnalité")
    nxt.add_argument("feature")
    nxt.add_argument("--project", type=Path, default=Path.cwd())
    grd = sub.add_parser("guard", help="verdict du garde-fou d'un agent, sans effet")
    grd.add_argument("agent")
    grd.add_argument("feature")
    grd.add_argument("ticket")
    grd.add_argument("--project", type=Path, default=Path.cwd())
    grd.add_argument("--factory-root", type=Path, default=DEFAULT_FACTORY_ROOT)
    adv = sub.add_parser("advance", help="faire avancer un ticket : garde-fou, commit, statut")
    adv.add_argument("feature")
    adv.add_argument("ticket")
    adv.add_argument("--project", type=Path, default=Path.cwd())
    adv.add_argument("--factory-root", type=Path, default=DEFAULT_FACTORY_ROOT)
    return parser


def _print_advance(feature: str, ticket: str, project: Path, factory: Path) -> int:
    result = advance(project.resolve(), feature, ticket, factory_root=factory.resolve())
    if result.ok:
        print(f"OK : {result.summary} → phase {result.phase} ({(result.commit or '')[:7]})")
        return 0
    print(f"Refusé : {feature}/{ticket} (phase {result.phase})")
    for reason in result.reasons:
        print(f"  - {reason}")
    return 1


def _print_guard(agent: str, feature: str, ticket: str, project: Path, factory: Path) -> int:
    ctx = GuardContext(project.resolve(), feature, ticket, agent, factory.resolve())
    verdict = check(agent, ctx)
    if verdict.ok:
        print(f"OK : {agent} sur {feature}/{ticket}")
        return 0
    print(f"Refusé : {agent} sur {feature}/{ticket}")
    for reason in verdict.reasons:
        print(f"  - {reason}")
    return 1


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
    if args.command == "advance":
        return _print_advance(args.feature, args.ticket, args.project, args.factory_root)
    if args.command == "guard":
        return _print_guard(args.agent, args.feature, args.ticket, args.project, args.factory_root)
    build_parser().print_help()
    return 0
