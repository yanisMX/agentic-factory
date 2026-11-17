"""Adaptateur des hooks Claude Code : modes stop et pre-bash.

Lit le JSON de Claude Code sur l'entrée standard. Code 2 = refus, raisons sur
la sortie d'erreur (transmises à l'agent) ; code 0 = accepté.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None, stdin: str | None = None) -> int:
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:], sys.stdin.read()))
