# 02: types d'interface et squelettes

Status: ready
Blocked by: 01
Spec stories: 1, 5, 9, 15
Security boundary: no
Kind: prep

## What to build
Créer les squelettes des modules de la fonctionnalité et leurs types d'interface, tels que décrits dans la section « Interfaces » de l'architecture : table des rôles, adaptateurs d'outil et leur protocole, lanceur, délégation, conversations, passage borné du runner, rôles et rôles en lecture seule dans la machine. Aucun comportement : les fonctions lèvent `NotImplementedError`.

## Acceptance criteria
- [ ] 1. Chaque module listé dans le bloc `factory-skeleton` de l'architecture existe et s'importe.
- [ ] 2. Les classes de données et constantes listées dans « Types créés par le ticket de préparation » existent avec leurs champs.
- [ ] 3. `make check` est vert (mypy strict compris).

## Seams under test
Garde-fou architecte (ticket `prep`).

## Notes
Mené par l'architecte. `READ_ONLY_ROLES` doit correspondre à `guards.READ_ONLY_AGENTS`.
