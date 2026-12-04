# 02: garde rouge par critère, sans squelettes, marqueur ni garde d'architecture

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Le garde de l'étape tests exige que chaque nouveau test échoue sur `AssertionError` ou `NotImplementedError`, avec des squelettes au format strict, ou porte le marqueur `factory_green_ok`. C'est la 1ʳᵉ cause de refus (18) et une cause fréquente en TypeScript (6).

Le nouveau garde juge par critère du ticket : chaque critère a au moins un test rouge. Un test couvre le critère que son nom ou sa docstring cite (`critère N`), pour pytest comme pour Vitest. Un test rouge peut échouer pour n'importe quelle raison ; seule une erreur qui empêche de lancer toute la suite est refusée. Un test déjà vert est accepté sans marqueur. Le contrôle des squelettes et le marqueur disparaissent, avec leurs tests.

La garde « note d'architecture » (1 refus) et le contrôle de périmètre du plan (3 refus) supposent un `architecture.md` que le chemin par défaut n'a plus : elles disparaissent aussi, dans les deux profils, avec leurs tests.

User stories : 11, 12, 13, 14, 15, 16, 18.

## Critères
1. Chaque critère a un test rouge, échec sur import manquant compris : passage accepté. (critère 4)
2. Un critère sans test rouge : refus qui nomme ce critère. (critère 4)
3. Une erreur de collecte de toute la suite : refus. (critère 5)
4. Un test de contrôle vert sans marqueur : pas de refus. (critère 6)
5. Le contrôle des squelettes et le marqueur `factory_green_ok` n'existent plus. (critère 11)
6. Les gardes des tests intouchables, de la configuration et de la suite existante refusent comme avant. (critères 7, 8, 9)
7. Un fichier source hors plan, dans un profil full, ne cause plus de refus. (critère 11)
8. Une fonctionnalité sans section « Changements d'architecture » n'est plus refusée. (critère 11)
