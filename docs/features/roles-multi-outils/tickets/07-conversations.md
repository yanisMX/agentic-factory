# 07: reprise du développeur après le commit rouge

Status: in-progress
Blocked by: 06
Spec stories: 6, 7
Security boundary: yes

## What to build
Comme avec SendMessage, le développeur délégué garde le contexte du ticket entre l'étape tests et l'étape code : `factory delegate` reprend la même conversation de la CLI. Après une review bloquante, il démarre une conversation neuve, pour que la correction ne soit pas jugée par le raisonnement de son auteur. Les conversations vivent dans `.factory/delegate/conversations.json`.

## Acceptance criteria
- [ ] 1. Phase `code`, dernier commit d'usine du ticket `red`, `tests-fix-<n>` ou `attempt-<n>`, conversation enregistrée du même outil : la CLI est lancée en reprise avec cet identifiant. (spec critère 7)
- [ ] 2. Après un commit de review bloquante (`review-<n>` ou `security-<n>`), la conversation est neuve et remplace l'entrée enregistrée. (spec critère 7)
- [ ] 3. Conversation enregistrée d'un autre outil (après un `--tool`) : conversation neuve.
- [ ] 4. Identifiant enregistré invalide pour l'outil (par exemple une option de ligne de commande) : conversation neuve, l'identifiant n'apparaît pas dans l'argv, une ligne au journal le signale. (menace C3)

## Seams under test
CLI de l'usine sur un ticket mené de bout en bout avec de faux exécutables ; `conversations.should_resume` en table de cas.

## Notes
Architecture : `conversations.py`.

Review 16-1, à appliquer ici : `invocation` lève `ValueError` sur un identifiant invalide (ticket 16). Valider l'identifiant lu dans `conversations.json` avant `invocation` : un identifiant invalide donne une conversation neuve, notée au journal, et non un passage en échec. Mettre à jour la règle de la section `conversations.py` de l'architecture.

Review 06-1, à appliquer ici : les jetons d'une reprise Codex sont cumulés sur le fil (`turn.completed.usage`). Soustraire le dernier total enregistré dans `conversations.json` pour noter les jetons du seul passage.
