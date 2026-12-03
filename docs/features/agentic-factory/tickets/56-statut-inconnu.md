# 56: un statut de ticket inconnu donne un message, pas une trace Python

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
`factory next agentic-factory` plante avec une trace Python : `StateError: ticket 32 « backlog » sans état dans state.json` (constaté le 2026-12-03). Six tickets (32, 34, 35, 36, 37, 40) portent `Status: backlog`, que le contrat ne connaît pas : un ticket va de `draft` à `ready`, `in-progress`, `done`, ou `blocked` (`ARTIFACTS.md`). Le message parle de `state.json`, alors que la faute est dans le ticket.

- `factory next` et `factory advance`, les deux commandes qui lisent l'état, affichent une ligne d'erreur au lieu d'une trace : le fichier du ticket, le statut lu et les statuts permis. Code de sortie 1.
- Le statut inconnu reste refusé : une faute de frappe ne doit pas choisir une phase en silence (même règle que `Profile: lite`, ticket 50). Pas d'alias `backlog`.
- Les six tickets `backlog` passent en `draft` : ce sont des idées gardées, pas des tickets prêts.

Fichiers : `factory/state.py` (message), `factory/cli.py` (erreur sans trace), les six tickets.

## Critères
1. Un ticket `Status: backlog` sans état : `factory next` sort avec le code 1 et une ligne qui nomme le fichier du ticket, `backlog` et les statuts permis ; aucune trace Python.
2. Même ticket : `factory advance` sort aussi avec le code 1 et la même ligne, sans trace ni commit.
3. Un ticket `Status: draft` sans état : `factory next` fonctionne comme avant.
4. Après le ticket, aucun ticket de `docs/features/agentic-factory/tickets/` ne porte un statut hors contrat.

Source : demande de l'utilisateur, 2026-12-03.
