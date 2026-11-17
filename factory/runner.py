"""Seul module, avec gitops, qui lance des processus (make, pytest)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RunResult:
    returncode: int
    output: str


def run(project: Path, *cmd: str) -> RunResult:
    result = subprocess.run(list(cmd), cwd=project, capture_output=True, text=True, check=False)
    return RunResult(result.returncode, result.stdout + result.stderr)
