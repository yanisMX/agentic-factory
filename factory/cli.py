"""Adaptateur ligne de commande de l'usine."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from factory import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory", description="Usine logicielle agentique.")
    parser.add_argument("--version", action="version", version=f"agentic-factory {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    build_parser().parse_args(argv)
    return 0
