# 39: une demande faite à un ticket suivant arrive dans son brief

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Une review écrit parfois « le ticket N doit faire X ». Aujourd'hui, cette phrase ne va jamais dans le brief du ticket N. Dans kanban-etape-4-relecteur, les reviews 04-1, 04-2 et 04-security-1 demandaient de borner les notes de graphiques « au plus tard au ticket 06 » : la demande s'est perdue, et elle a bloqué la sécurité finale (ticket 12 ajouté). Les reviews 08 et 09 ont aussi visé le ticket 10.

- `factory next` ajoute au brief d'un ticket N les fichiers de review des tickets précédents de la fonctionnalité qui citent « ticket N », « ticket NN » ou « au ticket NN ».
- Le reviewer du ticket N vérifie que chaque demande citée est traitée ou explicitement reportée.

## Critères
1. Une review du ticket 04 qui cite « ticket 06 » apparaît dans le brief de `next` pour le ticket 06, à chaque phase.
2. Une review qui ne cite aucun ticket suivant n'est pas ajoutée.
3. Le skill du reviewer demande de vérifier les demandes citées.

Source : rétrospective kanban-etape-4-relecteur (final-security cycle 1, 04-1, 08-security-1, 09-1), validée le 2026-11-26.
