"""Seul module, avec gitops, qui lance des processus (make, pytest)."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RunResult:
    returncode: int
    output: str


def run(project: Path, *cmd: str, env: Mapping[str, str] | None = None) -> RunResult:
    full_env = {**os.environ, **env} if env else None
    result = subprocess.run(
        list(cmd), cwd=project, env=full_env, capture_output=True, text=True, check=False
    )
    return RunResult(result.returncode, result.stdout + result.stderr)
