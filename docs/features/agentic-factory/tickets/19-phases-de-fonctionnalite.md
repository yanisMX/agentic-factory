# 19: Phases de fin de fonctionnalité dans `next` et `advance`

Status: ready
Blocked by: None
Spec stories: 44, 47, 48, 49
Security boundary: yes

## What to build
Quand tous les tickets sont `done`, `next` enchaîne les phases de fonctionnalité : sécurité finale (`factory-security-reviewer`), acceptation (`factory-acceptance-tester`), intégration (`factory-integrator`). Le pointeur courant et l'instantané portent sur le pseudo-ticket `final`, pour que le hook `stop` accepte ces agents ; `advance <feature> final` lit `reviews/final-security.md` ou `qa-report.md`, commite et passe à la phase suivante. Un défaut bloquant ou un échec d'acceptation arrête la fonctionnalité jusqu'à l'ajout d'un nouveau ticket.

## Acceptance criteria
- [ ] Tous les tickets `done` → `next` propose `factory-security-reviewer` sur `final`, et le hook `stop` accepte sa fin
- [ ] Sécurité finale propre → acceptation ; bloquante → arrêt « nouveau ticket », puis reprise après l'ajout et la fin de ce ticket
- [ ] Acceptation `pass` → intégration ; `fail` → arrêt « nouveau ticket »
- [ ] Intégration : seuls des documents modifiés et `make check` vert → fonctionnalité terminée, merge et push laissés à l'utilisateur
- [ ] Fichier attendu absent, ou agent en lecture seule qui modifie autre chose → refus sans transition
- [ ] Commits `final-security-<n>`, `qa-<n>`, `integration`, avec `Factory-Ticket: final`

## Seams under test
`next_step.next_step`, `advance.advance`, le hook `stop`.

## Notes
Écart 7 du projet d'essai (ticket 16). Le test « tout est terminé » du ticket 03 change : la fonctionnalité n'est terminée qu'après l'intégration.
