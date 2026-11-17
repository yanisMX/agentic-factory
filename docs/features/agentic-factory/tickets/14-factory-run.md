# 14: Skill `factory-run` : orchestration et rétrospective

Status: ready
Blocked by: 03, 09, 13
Spec stories: 50, 52, 53, 54, 56, 57, 59
Security boundary: no

## What to build
Le skill de la session principale : boucle `next` → lancer l'agent avec le brief → lire le rapport (écrire le fichier de review pour un reviewer) → `advance` → résumé. Arrêt sur `blocked`, `needs-input`, fin de fonctionnalité ou action irréversible. En fin de fonctionnalité : la rétrospective, avec `stats`, la proposition de règles et de retraits, et l'écriture uniquement après validation.

## Acceptance criteria
- [ ] Le skill ne choisit jamais lui-même l'agent ni la transition : il suit `next` et `advance`
- [ ] Il s'arrête et demande avant tout push, merge ou déploiement
- [ ] Il reprend une fonctionnalité interrompue à partir de `state.json`
- [ ] La rétrospective propose une règle par défaut apparu au moins 2 fois et liste les règles à retirer ; rien n'est écrit sans validation
- [ ] Une fonctionnalité sans interface a sa phase de design marquée `skipped`
- [ ] Le validateur d'`authoring-skills` accepte le skill

## Seams under test
Le validateur d'`authoring-skills` ; le comportement réel est vérifié au ticket 16.

## Notes

