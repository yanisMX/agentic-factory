# 16: durcissement des adaptateurs

Status: in-progress
Blocked by: 05
Spec stories: 4, 5, 6, 7, 8
Security boundary: yes
Kind: tooling

## What to build
Corriger les points mineurs des reviews 05-1 et 05-security-1 sur les adaptateurs, avant que `factory delegate` (ticket 06) et les hooks (ticket 09) les utilisent.

## Acceptance criteria
- [ ] 1. `invocation` refuse un `resume_id` ou un `session_id` qui n'est pas un identifiant valide de l'outil (`valid_conversation_id`), pour les trois outils.
- [ ] 2. L'argv de Codex coupe le réseau de la sandbox en écriture (`-c sandbox_workspace_write.network_access=false`), en neuf et en reprise.
- [ ] 3. `hook_command` distingue trois cas : un outil sans commande shell (à laisser passer), une commande shell lue, une entrée shell illisible (commande qui n'est pas un texte, ou en liste). Le troisième cas est signalé de façon que le hook puisse le refuser (C18).
- [ ] 4. L'environnement de l'outil lancé garde ses propres identifiants (`CLAUDE_CODE_OAUTH_TOKEN` pour Claude Code, `CODEX_API_KEY` pour Codex), et retire ceux des autres outils. La règle est notée à la menace C8.
- [ ] 5. Un test prouve le retrait d'une variable qui prolonge le nom de la clé de l'outil (par exemple `OPENAI_ORG_API_KEY` pour Codex).
- [ ] 6. agy n'est `ok` qu'après un événement de fin, et son rapport vient de `response` ou de la suite des fragments, jamais d'un seul fragment. Une sortie en code 0 sans événement de fin n'est pas `ok`.
- [ ] 7. Les branches non prouvées ont un test qui échoue sous leur mutation : `reset_from_probe` avec deux créneaux épuisés (l'heure la plus tardive gagne), `codex_error_info` avec un message neutre, et le hook `PreToolUse` passé à Claude Code par `--settings` (matcher `Bash`, commande `<hook_command> factory-<rôle>`).
- [ ] 8. `rate_limit_exceeded` n'est pas classé `quota`, mais `error`.

## Seams under test
`factory.tools.ADAPTERS` sur les fixtures de `tests/fixtures/tools/` ; aucun lancement de CLI réelle.

## Notes
Reviews `reviews/05-1.md` et `reviews/05-security-1.md`. Les jetons cumulés d'une reprise Codex se corrigent au ticket 07 ou 08 (soustraire le dernier total enregistré).
