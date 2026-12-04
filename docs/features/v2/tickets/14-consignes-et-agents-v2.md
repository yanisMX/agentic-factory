# 14: consignes multi-outils et agents v2

Status: ready
Blocked by: 05, 06, 07, 09
Security boundary: no

## Ce que livre ce ticket
Les consignes d'orchestration de la v2 deviennent tool-agnostiques : la CLI, le journal et le verrou forment le contrat commun, décrit dans l'`AGENTS.md` posé dans chaque projet ; `CLAUDE.md` pointe vers lui. La skill `factory-run` se réduit à l'orchestration Claude Code : deux validations, une idée coupée en 3 tickets au plus, résumé final des décisions prises sans l'utilisateur. Le développeur (sonnet) et le relecteur final (opus) reçoivent les consignes de la maquette, des captures, d'unslop et de l'accessibilité. Les autres agents restent pour le profil full.

User stories : 1, 3, 4, 10, 31.

## Critères
1. L'`AGENTS.md` posé décrit `next`, `advance`, `log`, `claim` et le journal, sans dépendre de Claude Code.
2. La skill `factory-run` limite une fonctionnalité de site à 3 tickets et demande deux validations seulement.
3. Le relecteur final est en opus, le développeur en sonnet ; leurs consignes citent unslop, l'accessibilité et les captures.
