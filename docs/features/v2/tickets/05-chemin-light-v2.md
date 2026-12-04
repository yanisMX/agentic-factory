# 05: chemin light v2 : red, green, revue finale unique

Status: ready
Blocked by: 01, 04
Security boundary: no

## Ce que livre ce ticket
En profil light, un ticket va de `ready` à `done` en deux passages du même développeur (red puis green), sans revue par ticket. Quand tous les tickets sont `done`, une revue finale unique. `clean` termine la fonctionnalité. `blocking` crée un ticket de correction groupé, construit comme les autres, puis une 2ᵉ revue. Un 2ᵉ `blocking` met la fonctionnalité en attente d'une décision humaine. La fin ajoute un bloc de synthèse de 5 lignes au journal : livré, décisions, dette, mesures de temps. Le profil full garde ses phases, avec les mêmes gardes. Le `state.json` de la v1 reste lisible.

User stories : 5, 6, 7, 8, 19, 20, 27.

## Critères
1. Light : un ticket passe de `ready` à `done` par red puis green. (critère 1)
2. Light : revue finale `clean` après le dernier ticket, la fonctionnalité est terminée. (critère 2)
3. Light : `blocking` crée un ticket de correction ; un 2ᵉ `blocking` arrête la fonctionnalité. (critère 3)
4. Full : les phases architecte, revue par ticket, sécurité, acceptance et intégration restent. (critère 12)
5. Un `state.json` de kanban-agent écrit par la v1 est lu sans erreur. (critère 13)
6. La fin d'une fonctionnalité ajoute le bloc de synthèse au journal. (critère 17)
