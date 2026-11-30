# 41: le garde juge aussi les tests Vitest

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Le garde rouge/vert ne lit que le rapport JSON du plugin pytest (`factory/pytest_plugin.py`). Les tests du front d'un projet (Vitest) lui échappent : un test rouge n'est pas vu, un test vert d'avance non plus, un test supprimé non plus. La fonctionnalité `interface` de kanban-agent a besoin de la même discipline sur ses tests TypeScript.

- Le garde lance aussi Vitest quand le projet en déclare (`package.json` avec un script de test Vitest), avec son rapport JSON, et fusionne ses résultats avec ceux de pytest, par identifiant de test (`chemin::nom` des blocs `describe`/`it`).
- Raison d'échec : un `expect` qui échoue vaut `AssertionError` ; un module absent ou une erreur de mise en place est refusé, comme `Failed` pour pytest (F-015).
- Le marqueur « vert d'avance » existe aussi côté Vitest : `it.factoryGreenOk(reason, nom, fn)` ou une annotation équivalente lisible dans le rapport, avec une raison obligatoire (F-010).
- Les règles de diff des tests (test supprimé, test modifié après le commit rouge, test hors liste à l'étape `tests-fix`) s'appliquent aux fichiers `*.test.ts` et `*.test.tsx`.
- Les squelettes acceptés côté TypeScript : fonctions et composants dont le corps lève `new Error("not implemented")`, déclarés dans le bloc `factory-skeleton` de l'architecture.

## Critères
1. Sur un projet d'essai avec pytest et Vitest, un test Vitest rouge sur `expect` est accepté à l'étape tests ; un test Vitest qui échoue sur un import absent est refusé.
2. Un test Vitest vert sans marqueur est refusé ; avec marqueur et raison, il est accepté.
3. Supprimer ou modifier un test Vitest après le commit rouge est refusé à l'étape code.
4. Un projet sans `package.json` marche exactement comme aujourd'hui.
5. Un squelette TypeScript qui contient de la logique est refusé à l'étape tests.

Source : spec `interface` de kanban-agent, question 1, tranchée le 2026-11-30 (A).
