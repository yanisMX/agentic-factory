# 28: les commits d'un ticket sont cherchés dans sa fonctionnalité

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Bug relevé sur kanban-agent (étape 1 du Kanban et durcissement, 2026-11-18) : `gitops.factory_commits(project, ticket)` repère les commits par numéro de ticket seul. Deux fonctionnalités ont chacune un ticket 02 ; la seconde voit donc les commits de la première. Effets observés :
- `factory next` a affiché comme « commit rouge » du ticket 03 du durcissement le commit rouge du ticket 03 de l'étape 1 ;
- `review_number` a compté les revues de l'autre fonctionnalité : la première revue du ticket 02 était attendue en `02-3.md` au lieu de `02-1.md`, et l'écriture en `02-1.md` a été refusée.
Les commits de l'usine portent désormais la fonctionnalité, et toutes les recherches par ticket sont filtrées par fonctionnalité.

## Critères d'acceptation
- [ ] Chaque commit créé par `advance` porte une ligne de pied `Factory-Feature: <slug>`
- [ ] `factory next` n'affiche que le commit rouge du ticket dans la fonctionnalité demandée ; un ticket sans commit rouge dans sa fonctionnalité n'affiche aucun commit rouge
- [ ] Le numéro de revue attendu (`reviews/NN-<n>.md`, `reviews/NN-security-<n>.md`) ne compte que les revues de la fonctionnalité
- [ ] Les autres recherches par ticket (dernier commit rouge, tentatives, garde-fous) sont filtrées de la même façon
- [ ] Les commits plus anciens, sans `Factory-Feature`, restent pris en compte pour la fonctionnalité en cours si elle les a créés (règle à fixer par l'architecte de l'usine) et ne sont jamais attribués à une autre fonctionnalité
- [ ] Un test de régression reproduit le cas de kanban-agent : deux fonctionnalités avec un ticket 02 dans le même historique (règle F-001)

## Notes
- Code concerné : `factory/gitops.py` (`factory_commits`, `latest_red`), `factory/next_step.py`, `factory/reviews.py` (`review_number`).
- Pour les anciens commits, la proposition par défaut est de ne regarder que les commits postérieurs au commit `docs(<slug>): plan` de la fonctionnalité.
- Les phases de fin ne sont pas touchées : elles comptent déjà leurs cycles dans `state.json`.
