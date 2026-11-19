# 30: l'usage d'un passage s'enregistre après coup, sans bloquer la boucle

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Décision prise avec l'élève le 2026-11-19, à la rétrospective de `kanban-etape-2-http` et de `durcissement-3` (kanban-agent).

Le ticket 29 écrit les jetons et la durée d'un passage dans le commit d'`advance` (`Factory-Tokens`, `Factory-Duration-Ms`). Mais la notification qui porte ces chiffres (`<usage>`) n'arrive qu'après le rapport de l'agent, et souvent après la fin du tour de l'orchestrateur. Quand l'orchestrateur l'attend, la boucle se bloque (3 fois sur `kanban-etape-2-http`). Quand il ne l'attend pas, la mesure est perdue : 19 passages sur 20 sont « inconnus » dans `durcissement-3`. `factory stats` ne mesure donc plus rien.

Ce ticket sépare les deux : `advance` se lance dès le rapport, comme aujourd'hui, et une nouvelle commande `factory usage` rattache l'usage au passage quand la notification arrive.

## Critères d'acceptation
- [ ] `factory usage <feature> <ticket> --tokens N --duration-ms N` rattache l'usage au **dernier passage** enregistré de ce ticket, accepté ou refusé ; les deux valeurs sont des entiers positifs, et au moins une est donnée
- [ ] Une valeur invalide, un ticket sans passage, ou un passage qui a déjà un usage sont refusés avec un message clair, sans rien écrire
- [ ] `factory stats <feature>` compte l'usage rattaché après coup comme celui écrit par `advance` ; un passage sans usage reste « inconnu », jamais 0
- [ ] `factory usage` ne réécrit pas l'historique (pas d'`--amend`, pas de rebase) et ne casse aucun garde-fou de la passe suivante (`next` puis `advance` restent acceptés juste après)
- [ ] Le skill `factory-run`, étape 4, dit : lancer `advance` dès le rapport, sans `--tokens`/`--duration-ms` ; quand la notification de fin arrive, lancer `factory usage` avec son `total_tokens` et son `duration_ms`. Il revient sur la consigne « attendre la notification avant advance » (commit `f93fc4c`)
- [ ] `advance --tokens/--duration-ms` continue de marcher (compatibilité)
- [ ] README et architecture de l'usine à jour

## Notes
- Où écrire l'usage, à trancher par l'architecte : un petit commit dédié (lignes de pied `Factory-Usage-For: <sha>`), une note Git (`refs/notes/factory`, à pousser à part), ou `state.json`. Critère de choix : survivre au push et à la fusion dans `main`, sans bruit inutile dans l'historique du projet.
- Agent repris par SendMessage : l'usage de la notification est peut-être cumulé depuis le lancement (question laissée ouverte par le spike du ticket 29). Si c'est le cas, `stats` ne doit pas compter deux fois l'étape tests.
- Limite à dire dans le README : `stats` mesure les agents de l'usine, pas la session de l'orchestrateur (visible avec `/cost` ou `/usage` dans Claude Code).
