# 51: profil light — une seule revue finale

Status: done
Blocked by: 50
Security boundary: no

## Ce que livre ce ticket
En profil `full`, une fonctionnalité finit par 3 agents : sécurité finale, acceptation, intégration. En profil `light`, ils sont remplacés par une seule phase, `final-review` : `factory-reviewer` relit le diff complet de la fonctionnalité contre la spec (critères d'acceptation), les standards et la sécurité. Il écrit `reviews/final-review.md` au format des reviews (`Status: clean | blocking`).

- `clean` → la fonctionnalité est `done` : le merge et le push restent à l'humain, sans intégrateur.
- `blocking` → `needs-ticket`, comme en profil `full` ; un ticket ajouté puis terminé relance `final-review` (`final-review-2.md`).

Cette revue unique compense l'absence de review par ticket (ticket 50).

## Critères
1. Profil `light`, tous les tickets `done` : `factory next` nomme `factory-reviewer`, phase `final-review`, ticket `final`.
2. `reviews/final-review.md` `clean` : `advance` commite `final-review-1` et la fonctionnalité est `done`.
3. `blocking` : la fonctionnalité passe à `needs-ticket` ; après un nouveau ticket terminé, `next` relance `final-review`.
4. Profil `full` : rien ne change.
5. `agents/factory-reviewer.md` décrit la revue finale du profil light.

Source : demande de l'utilisateur, 2026-12-02.
