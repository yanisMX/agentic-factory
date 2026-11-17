# 25: Numéro du fichier de review indépendant du compteur de blocages

Status: ready
Blocked by: 10
Security boundary: no

## Ce que livre ce ticket
Écart 13 du projet d'essai : `review_cycles` ne compte que les reviews bloquantes (limite de 3), mais servait aussi à nommer le fichier attendu. Après une review propre puis une sécurité bloquante, l'usine attendait de nouveau `NN-1.md`, déjà existant, et refusait `NN-2.md`. Le numéro du fichier et du commit vient désormais des passages de review déjà commités.

## Critères d'acceptation
- [ ] Après `review-1` propre et `security-1` bloquante, la review suivante est `NN-2.md`, commitée `review-2`
- [ ] Les reviews existantes ne sont jamais réécrites
- [ ] Même règle pour les reviews de sécurité
