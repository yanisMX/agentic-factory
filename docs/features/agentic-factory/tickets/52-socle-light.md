# 52: profil light — socle Python posé par init, sans agent

Status: done
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Le ticket 00 (socle) coûte environ 6 passages d'agents pour poser un outillage qui est toujours le même en Python. `factory init --light` le pose directement, à partir des gabarits de `templates/python/` :

- `Makefile` à 5 portes et `.github/workflows/ci.yml` (déjà dans les gabarits) ;
- `pyproject.toml` (ruff, mypy strict, pytest, un contrat import-linter « le cœur n'importe aucun adaptateur »), `.gitleaks.toml`, `.gitignore` ;
- `src/<paquet>/` avec `core.py` et `cli.py`, et un test `tests/test_socle.py` ;
- `docs/architecture.md` et `docs/standards.md`, comme `init`.

Aucune fonctionnalité `socle` n'est créée. Le nom du paquet vient du dossier : minuscules, tout autre caractère devient `_`.

`--light` ne s'applique qu'à un projet neuf : un projet existant a besoin du ticket de documentation de l'existant. Il est refusé avec un message qui dit d'utiliser `factory init`. Rien n'est jamais écrasé.

Vérifié à la main : `uv sync` puis `make check` passent sur un projet généré.

## Critères
1. Projet neuf : tous les fichiers listés sont créés, sans `docs/features/socle`.
2. Le nom du paquet est dérivé du dossier (`Mon-Outil 2` → `mon_outil_2`) et utilisé dans `pyproject.toml` et `src/`.
3. Projet existant : refus, aucun fichier créé.
4. `factory init --light` affiche la suite : `uv sync`, `make check`, commit.

Source : demande de l'utilisateur, 2026-12-02.
