# 46: tests-fix par un helper partagé

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Une review bloquante `[tests]` demande parfois de corriger un faux ou un helper partagé d'un fichier de tests, pas le corps des tests. Exemple : `interface` (kanban-agent), review 09-1 : le faux serveur `adminHttp()` renvoyait des tableaux nus au lieu de `{users}` / `{invitations}`. Après la correction, 14 tests au corps inchangé passent au rouge pour la bonne raison. Le garde de l'étape tests les compte comme « test existant cassé » et refuse le passage.

En phase `tests-fix` seulement : un test au corps inchangé, dans un fichier de tests modifié par le passage, qui échoue sur un type rouge admis (AssertionError, NotImplementedError, TestingLibraryElementError), compte comme un test modifié. L'étape `code` doit le remettre au vert, comme tout test rouge.

La phase `ready` reste stricte. Un test d'un fichier non modifié qui casse reste refusé dans les deux phases.

## Critères
1. `tests-fix` : helper modifié dans le fichier, test inchangé rouge sur AssertionError → accepté.
2. `ready` : même cas → refusé (« test existant cassé »).
3. `tests-fix` : test cassé dans un fichier non modifié → refusé.

Source : interface, ticket 09, refus du 2026-12-01.
