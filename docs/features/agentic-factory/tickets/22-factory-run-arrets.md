# 22: `factory-run` : arrêts justes et session à la racine du projet

Status: ready
Blocked by: 19
Spec stories: 53, 54
Security boundary: no

## What to build
Le skill ne s'arrête que pour un défaut bloquant à décider, un ticket bloqué, une spec ou une architecture à changer, ou une action irréversible ; les questions ouvertes sur des défauts mineurs sont notées dans le résumé sans arrêter la boucle. Il exige d'être lancé depuis une session ouverte à la racine du projet, et suit `next` aussi pour les phases de fin de fonctionnalité.

## Acceptance criteria
- [ ] Les défauts mineurs et les questions qui ne portent que sur eux n'arrêtent pas la boucle
- [ ] Le skill vérifie que la session est à la racine du projet (même dossier que `git rev-parse --show-toplevel`)
- [ ] La fin de fonctionnalité suit `next` et `advance <feature> final`
- [ ] Le README de l'usine le dit

## Seams under test
Le validateur d'`authoring-skills` et le texte du skill.

## Notes
Écarts 1 et 6 du projet d'essai (ticket 16).
