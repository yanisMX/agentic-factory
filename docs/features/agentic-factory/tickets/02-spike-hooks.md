# 02: Spike : vérifier le comportement réel des hooks d'agents

Status: ready
Blocked by: None
Spec stories: 39, 58
Security boundary: no

## What to build
Spike limité dans le temps : vérifier dans Claude Code, avec un agent jetable, que ce que la doc annonce fonctionne vraiment avant de construire dessus. Le livrable est une réponse écrite dans la section 6 de l'architecture, pas du code de production.

## Acceptance criteria
- [ ] Constaté : un hook `Stop` déclaré dans un agent se déclenche à sa fin, et un code de sortie 2 l'empêche de terminer en lui transmettant le message
- [ ] Constaté : un hook `PreToolUse` sur `Bash` déclaré dans un agent peut refuser une commande avec explication
- [ ] Constaté : le JSON reçu contient `agent_type` égal au `name` de l'agent
- [ ] Constaté : `$HOME` est développé dans la commande du hook
- [ ] Constaté : `omitClaudeMd`, `disallowedTools: Agent` et `maxTurns` ont l'effet annoncé
- [ ] Constaté : le comportement après plusieurs blocages consécutifs
- [ ] Les constats et tout écart avec l'architecture sont écrits dans la section 6 de l'architecture ; l'agent jetable est supprimé

## Seams under test
Aucun (spike manuel).

## Notes
Si un constat contredit l'architecture, l'architecture est mise à jour avant les tickets 10 et 13.
