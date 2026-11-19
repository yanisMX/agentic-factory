# 31: comprendre pourquoi le hook `Stop` du développeur n'a pas bloqué un test vert sans marqueur

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Décision prise avec l'élève le 2026-11-19, à la rétrospective de `kanban-etape-2-http` et de `durcissement-3` (kanban-agent).

Dans `durcissement-2` puis dans `durcissement-3`, `factory-developer` a terminé son étape tests avec un test témoin vert d'avance sans `factory_green_ok` (`test_post_tools_list_with_valid_token_is_200` dans `durcissement-3`). C'est `advance` qui l'a refusé, après coup ; le hook `Stop` de l'agent, qui applique le même garde-fou, aurait dû le bloquer avant, et l'agent aurait corrigé dans son contexte. Sur le projet d'essai, ce même cas avait été refusé par le hook `Stop` (`essai/controle.md`, ligne 13). Chaque refus que le hook laisse passer coûte un passage entier et un agent relancé.

Ce ticket trouve la cause d'abord, puis la corrige. C'est un spike suivi d'une correction : la réponse est écrite dans l'architecture de l'usine avant tout changement de code.

## Critères d'acceptation
- [ ] Le spike rejoue le cas sur `~/dev/factory-essai` (session `claude -p` à la racine, agent `factory-developer`, phase `ready`, un test témoin vert sans marqueur) et note dans l'architecture de l'usine : le hook s'est-il déclenché, qu'a-t-il renvoyé, l'agent a-t-il vu le refus
- [ ] Les causes vérifiées une à une, avec le résultat de chacune : hook non déclenché (agent lancé par l'outil Agent, ou repris par SendMessage), hook déclenché mais garde-fou choisi pour une autre phase, sortie du hook non bloquante (code de sortie, format), différence de calcul entre le garde-fou du hook et celui d'`advance` (instantané, tests repérés comme nouveaux)
- [ ] Une fois la cause connue : un test de régression (règle F-001) reproduit le cas par l'entrée du hook et échoue avant la correction
- [ ] Après correction, le hook `Stop` refuse le test témoin sans marqueur, avec le même message qu'`advance`
- [ ] Si la cause est hors de l'usine (comportement de Claude Code), la limite est écrite dans le README de l'usine et `controle.md`, sans contournement fragile

## Notes
- Le spike du ticket 29 a constaté que le hook `Stop` se déclenche à chaque reprise d'un agent : vérifier que c'est toujours vrai pour un premier passage lancé par l'outil Agent depuis une session interactive (et pas seulement `claude -p`).
- Ne pas commiter dans le dépôt de l'usine pendant qu'une session d'essai tourne (garde-fou « usine modifiée »).
