# 06: Repérage des nouveaux tests et de leur issue

Status: ready
Blocked by: 01
Spec stories: 28, 62
Security boundary: no

## What to build
Le greffon pytest de l'usine écrit, pour chaque test, son identifiant, son issue et le type d'exception. `testdiff` compare la liste et le texte source de chaque test entre la référence et l'arbre de travail, et classe chaque test en « nouveau ou modifié » ou « inchangé », avec son résultat. Le marqueur `factory_green_ok` (avec justification) est reconnu.

## Acceptance criteria
- [ ] Un test ajouté, ou dont le corps a changé, est classé « nouveau ou modifié » ; un test d'un fichier modifié mais dont le corps est identique est classé « inchangé »
- [ ] Pour chaque test, l'issue et le type d'exception sont connus : `AssertionError`, `NotImplementedError`, `ImportError`, erreur de syntaxe, etc.
- [ ] Un test marqué `factory_green_ok` sans justification est signalé
- [ ] Le greffon fonctionne sur un projet qui ne le connaît pas, sans installation

## Seams under test
`testdiff.classify_tests`, sur des projets d'essai temporaires avec un vrai pytest.

## Notes

