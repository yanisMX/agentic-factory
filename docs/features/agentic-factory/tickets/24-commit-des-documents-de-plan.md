# 24: Commit des documents de plan avant la boucle

Status: ready
Blocked by: 22
Security boundary: no
Kind: docs

## Ce que livre ce ticket
Écart 10 du projet d'essai : `design.md` (même en `skipped`) doit être écrit avant la boucle, mais le skill interdisait tout commit à l'orchestrateur ; non commité, il fait refuser le premier passage. Le skill dit maintenant que l'orchestrateur commite lui-même, une seule fois et avant la première `factory next`, les documents de plan approuvés.

## Critères d'acceptation
- [ ] La section « Design » du skill demande un commit `docs(<feature>): plan` des documents de plan avant la boucle
- [ ] L'interdiction de commiter est limitée à la boucle
