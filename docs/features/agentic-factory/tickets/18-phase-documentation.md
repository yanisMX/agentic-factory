# 18: Phase « documentation » dans la machine à états

Status: ready
Blocked by: None
Spec stories: 11, 12
Security boundary: no

## What to build
Un ticket de documentation (`Kind: docs`), comme « documenter l'existant », suit son propre cycle : l'architecte écrit, un garde-fou vérifie que seuls des documents ont changé, `advance` commite et passe le ticket en `done`. La fonctionnalité `socle` d'un projet existant peut ainsi se terminer.

## Acceptance criteria
- [ ] `next` confie un ticket `Kind: docs` à `factory-architect`
- [ ] Un fichier hors `docs/` modifié pendant ce passage → refus
- [ ] Passage honnête → commit `factory(NN): docs`, ticket `done`
- [ ] `init` génère le ticket 01 en `ready` avec `Kind: docs`
- [ ] Le hook `stop` de l'architecte rejoue ce garde-fou

## Seams under test
`machine.transition`, `advance.advance`, `next_step.next_step`, `init`.

## Notes
Décision de l'élève du 2026-11-17 (question ouverte du ticket 15, option b).
