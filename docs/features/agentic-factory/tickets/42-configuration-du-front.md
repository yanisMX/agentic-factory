# 42: le garde protège la configuration du front

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Le garde « configuration inchangée » (`factory/guards/config.py`) refuse, hors d'un ticket `tooling`, un changement de `.gitleaks.toml`, des sections `[tool.*]`, du Makefile ou de la CI. Il ne connaît pas la configuration d'un front : un ticket `code` peut affaiblir le lint, les types ou les tests du front (`package.json`, `eslint.config.*`, `tsconfig*.json`, `vite.config.*`, `vitest.config.*`) sans être refusé.

- Hors d'un ticket `tooling`, le garde refuse un changement de ces fichiers, où qu'ils soient dans le projet (hors `node_modules`), et du fichier de verrouillage (`package-lock.json`).
- F-012 cite ces fichiers parmi les portes de contrôle.

## Critères
1. Un ticket `code` qui modifie `web/eslint.config.js`, `web/tsconfig.json`, `web/vite.config.ts` ou `web/package.json` est refusé, avec le fichier nommé.
2. Un ticket `tooling` qui modifie les mêmes fichiers est accepté.
3. Un projet sans front marche comme aujourd'hui.

Source : architecture de `interface` (kanban-agent), question ouverte 3, 2026-11-30. À faire avant le ticket 02 d'`interface`.
