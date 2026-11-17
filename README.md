# Agentic Factory

Usine logicielle agentique locale pour Claude Code : chaque ticket traverse un cycle TDD à agents spécialisés (tests rouges, puis code vert, review, acceptation), dont les règles sont garanties par des scripts déterministes plutôt que par des consignes.

> En construction. Spec, architecture et tickets : `docs/features/agentic-factory/`.

## Développement

```bash
uv sync          # outils de développement dans .venv (Python 3.12)
make check       # lint, types, invariants d'imports, secrets, tests
```

Prérequis : `uv`, `gitleaks`, `make`, `git`. L'usine elle-même n'a aucune dépendance d'exécution (bibliothèque standard uniquement).
