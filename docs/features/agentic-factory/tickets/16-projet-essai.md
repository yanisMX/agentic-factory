# 16: Projet d'essai : une fonctionnalité de bout en bout

Status: ready
Blocked by: 08, 09, 11, 13, 14, 15
Spec stories: 26, 32, 39, 46
Security boundary: no

## What to build
L'usine installée pour de vrai fait traverser à une petite bibliothèque une fonctionnalité complète, avec de vrais agents, et chaque garde-fou est volontairement contourné au moins une fois. Le livrable est un rapport d'acceptation et la liste de contrôle cochée ; les valeurs de `maxTurns` sont calibrées.

## Acceptance criteria
- [ ] Une fonctionnalité du projet d'essai passe par toutes les phases jusqu'à `done` et à la rétrospective
- [ ] Chaque contournement de la liste a été tenté et vu refusé : test modifié par le software engineer, implémentation dans un squelette, test vert d'avance, commit ou stash d'agent, fichier modifié par un reviewer, statut falsifié, usine modifiée, fin d'agent avec contrôle rouge
- [ ] Le dépassement de la limite d'itérations et de 2 cycles de review mène à `blocked`
- [ ] Les valeurs de `maxTurns` sont ajustées dans l'architecture
- [ ] Les écarts constatés deviennent des tickets ou des corrections

## Seams under test
Le projet d'essai, à la main, avec la liste de contrôle.

## Notes
Ensuite : intégration (architecture de projet de l'usine, README complet) puis premier usage réel sur l'étape 1 du Kanban.
