# 15: mesure du temps, du oui sur la maquette au déploiement

Status: ready
Blocked by: 04, 07, 11
Security boundary: no

## Ce que livre ce ticket
`factory stats` donne le temps entre le « oui » sur la maquette et le déploiement, lu dans le journal. C'est l'objectif de rapidité de la v2 : environ 2 heures, mesuré, pas imposé.

User stories : 44.

## Critères
1. `factory stats` affiche le temps entre la ligne du « oui » sur la maquette et la ligne de déploiement. (critère 28)
2. Sans l'une des deux lignes, la durée est inconnue, jamais 0.
