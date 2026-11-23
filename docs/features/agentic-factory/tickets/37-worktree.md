# 37: l'usine fonctionne dans un worktree Git

Status: backlog
Blocked by: None
Security boundary: yes

## Ce que livre ce ticket
`factory next` échoue dans un worktree : l'instantané lit la configuration Git dans `git rev-parse --git-dir`, qui vaut `.git/worktrees/<nom>/` et n'a pas de `config` (FileNotFoundError, constaté le 2026-11-23 dans `~/dev/kanban-agent-etape-4`). La configuration et les hooks sont dans le dossier Git commun.

- L'empreinte « configuration et hooks inchangés » lit `config` et `hooks/` dans `git rev-parse --git-common-dir`, et la configuration propre au worktree (`config.worktree`) si elle existe.
- Le garde « configuration inchangée » garde la même force : modifier la configuration commune depuis le worktree est refusé.
- Le hook des agents situe toujours le projet par le dossier de la session ; un worktree est un projet à part entière.

## Critères
1. `factory next` et `advance` fonctionnent dans un worktree.
2. Une modification de `config` commune ou d'un hook, faite depuis le worktree pendant un passage, est refusée.
3. Le comportement dans un dépôt ordinaire est inchangé.

Source : construction de kanban-etape-4-relecteur, 2026-11-23 ; utile pour construire deux fonctionnalités en parallèle (étapes 4 et 5).
