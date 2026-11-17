#!/bin/sh
# Lanceur de l'installation : python -m factory install [--dry-run] [--home DOSSIER]
set -eu
cd "$(dirname "$0")"
if command -v uv >/dev/null 2>&1; then
    exec uv run --quiet python -m factory install "$@"
fi
exec python3 -m factory install "$@"
