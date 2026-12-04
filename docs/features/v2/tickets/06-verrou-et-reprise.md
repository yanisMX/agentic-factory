# 06: verrou du projet et reprise par next

Status: ready
Blocked by: 04
Security boundary: no

## Ce que livre ce ticket
Un seul orchestrateur travaille à la fois sur un projet. `factory claim` prend le verrou, avec l'outil et l'heure. Le verrou vit hors de git. Chaque commande de l'usine renouvelle son activité ; il expire après 30 minutes sans activité. `factory claim --force` le reprend et l'écrit au journal. `factory next` affiche le détenteur du verrou, tout le journal, puis l'étape suivante.

User stories : 28, 29, 30.

## Critères
1. Verrou tenu et actif : `factory claim` d'un autre orchestrateur est refusé. (critère 18)
2. Après 30 minutes sans activité, `factory claim` réussit. (critère 18)
3. `factory claim --force` reprend le verrou et ajoute une ligne au journal. (critère 18)
4. `factory next` affiche le détenteur, tout le journal, puis l'étape suivante. (critère 19)
