# 03: le garde lance la suite en parallèle

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Reprend le ticket 40 de la v1. Sur kanban-agent, le garde relance la suite en série à chaque passage (environ 6 minutes, contre 1 min 20 en parallèle). Le plugin de l'usine collecte les résultats par identifiant de test depuis les workers pytest-xdist. Le garde passe `-n auto` quand pytest-xdist est installé dans le projet, sinon il reste en série.

User stories : 21.

## Critères
1. Avec pytest-xdist installé, le garde lance la suite en parallèle. (critère 14)
2. Les résultats par identifiant de test (succès, échec et raison) sont les mêmes qu'en série. (critère 14)
3. Sans pytest-xdist, le garde reste en série.
