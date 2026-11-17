# 09: Reviews, cycles et statistiques

Status: ready
Blocked by: 05
Spec stories: 14, 33, 42, 43, 44, 46, 47, 55
Security boundary: no

## What to build
`advance` sait sortir des phases `review` et `security-review` en lisant le fichier de review commité (`reviews/<ticket>-<cycle>.md` ou `reviews/final-security.md`) et sa ligne `Status:`. Il route vers `done`, `security-review`, `tests-fix` ou `code`, compte les cycles et passe en `blocked` au-delà de 2. `factory stats` compte les défauts bloquants par catégorie.

## Acceptance criteria
- [ ] Review `clean` et ticket non marqué sécurité → `done`
- [ ] Review `clean` et ticket marqué sécurité → `security-review`
- [ ] Review `blocking` dont les défauts visent les tests → `tests-fix` ; sinon → `code`
- [ ] Troisième review `blocking` d'un même ticket → `blocked`
- [ ] Une phase de review sans fichier de review correspondant → refus, sans transition
- [ ] Le commit de review porte la phase `review-<n>` ou `security-<n>`
- [ ] `factory stats` affiche le nombre de défauts bloquants par catégorie et par ticket

## Seams under test
`advance.advance`, `stats`, et les CLI `factory advance` et `factory stats`.

## Notes

