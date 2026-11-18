# 27: `advance` vérifie que les changements d'architecture sont notés

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Écart relevé à la rétrospective du durcissement de kanban-agent (2026-11-18), revue 02-4 : l'ingénieur a modifié `app/kanban/mcp_server.py`, un module que le plan de la fonctionnalité ne listait pas, et changé le schéma publié d'un outil. Son rapport disait avoir noté le changement dans « Changements d'architecture » ; le fichier n'avait pas bougé. Seule une revue l'a vu, au prix d'un cycle complet. La règle F-009 reposait sur la parole de l'agent : `factory advance` la vérifie désormais mécaniquement en phase `code`.

## Critères d'acceptation
- [ ] En phase `code`, si le diff du passage modifie un fichier source que l'architecture de la fonctionnalité ne mentionne pas, et que la section « Changements d'architecture » de cette architecture est inchangée, `advance` refuse le passage avec une raison qui nomme le ou les fichiers
- [ ] Le même passage est accepté dès que la section « Changements d'architecture » est modifiée dans le passage
- [ ] Un fichier source mentionné dans l'architecture (par son chemin) ne déclenche pas le refus
- [ ] Les fichiers de tests, les documents (`docs/`) et `state.json` ne déclenchent pas le refus
- [ ] Les autres phases (`red`, `tests-fix`, revues, phases de fin) ne sont pas touchées
- [ ] Un test de régression reproduit le cas du ticket 02 du durcissement de kanban-agent (règle F-001)

## Notes
- « Fichier source » et « mentionné » sont à définir par l'architecte de l'usine : la proposition par défaut est un chemin relatif qui apparaît tel quel dans `architecture.md` de la fonctionnalité, et les extensions de code du projet.
- Le diff du passage se mesure depuis l'instantané pris par `factory next`, comme les autres garde-fous.
- Le refus compte comme une tentative, comme les autres refus du garde-fou.
