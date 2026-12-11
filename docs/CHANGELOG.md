# Journal des changements

## 2026-12-11 — roles-multi-outils

- Chaque rôle du pipeline peut être tenu par Claude Code, Codex ou Antigravity (`factory roles`, `factory roles set|reset`, `factory delegate`).
- `factory next` affiche l'outil du rôle ; `factory advance` lit le passage délégué (usage, durée dépassée, quota).
- Reviewers en lecture seule pour chaque outil ; hooks `pre-bash` par outil ; courtier Studio par socket Unix (client seul).
- `factory install` pose les skills pour Codex et Antigravity.
- Contrats import-linter pour `roles`, `prompt`, `tools` et `launch`.
