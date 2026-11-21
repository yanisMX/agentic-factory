# 35: `factory unblock` remet un ticket bloqué en route, avec une trace

Status: backlog
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Un ticket `blocked` (3 refus ou 3 revues bloquantes) ne peut repartir qu'en modifiant `state.json` et la ligne `Status:` à la main, ce que les règles interdisent. Dans kanban-etape-3-agents, le ticket 05 a été débloqué ainsi, par exception validée par l'utilisateur.

- `factory unblock <feature> <ticket> --phase <phase> --raison "<texte>"` remet le ticket dans la phase choisie, remet ses compteurs à zéro, retire `blocked_reason` et repasse le ticket en `in-progress`.
- Le changement est commité par la commande, avec la raison et `Factory-Agent: manuel` dans le message.
- Refus si le ticket n'est pas `blocked`, ou si la phase n'existe pas pour son `Kind`.

## Critères
1. Un ticket bloqué repart dans la phase demandée, compteurs à zéro, avec un commit qui contient la raison.
2. La commande refuse un ticket non bloqué et une phase inconnue.

Source : rétrospective kanban-etape-3-agents, validée le 2026-11-21.
