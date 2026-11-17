# 07: Vérification des squelettes par AST

Status: ready
Blocked by: 01
Spec stories: 27, 37
Security boundary: no

## What to build
Le bloc `factory-skeleton` de l'architecture d'une fonctionnalité est lu, et `skeleton` vérifie qu'un fichier de squelette ne contient que ce qui est permis : fonctions et méthodes dont le corps est une docstring éventuelle suivie de `...` ou de `raise NotImplementedError`, classes d'erreur vides, classes ne contenant que des méthodes squelettes, imports nécessaires aux signatures.

## Acceptance criteria
- [ ] Le bloc `factory-skeleton` est lu ; un fichier hors de la liste est signalé
- [ ] Une fonction dont le corps contient autre chose qu'une docstring puis `...` ou `raise NotImplementedError` est signalée
- [ ] Un champ de modèle de données, une énumération, une constante ou une instruction au niveau du module ajoutés sont signalés
- [ ] Une classe d'erreur vide et une classe à méthodes squelettes sont acceptées
- [ ] Seules les parties ajoutées ou modifiées par rapport à la référence sont jugées : le code déjà implémenté d'un fichier existant n'est pas signalé

## Seams under test
`skeleton.skeleton_violations`.

## Notes

