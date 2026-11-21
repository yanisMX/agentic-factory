# 34: un ticket de retrait déclare les tests qu'il supprime

Status: backlog
Blocked by: None
Security boundary: yes

## Ce que livre ce ticket
Le garde de l'étape tests refuse toute suppression de test. Un ticket qui retire une fonctionnalité (kanban-etape-3-agents, ticket 09 : ancienne API) n'a donc aucun chemin légal : un commit manuel `tests-retrait` a été nécessaire, et le développeur supprimait au passage 5 tests encore utiles (contrôle `USER app` du Dockerfile, refus d'un jeton invalide), dont 3 de sécurité.

- Le ticket contient une section « Tests retirés » : la liste exacte des tests (fichier::nom) et, pour chacun, le comportement retiré qu'il vérifiait.
- Le garde de l'étape tests accepte la suppression des seuls tests listés et refuse toute autre suppression, en nommant le test.
- Le reviewer vérifie que chaque test listé ne protège que du comportement retiré par la spec.

## Critères
1. Supprimer un test listé est accepté ; en supprimer un non listé est refusé avec son nom.
2. Un ticket sans section « Tests retirés » garde le comportement actuel (toute suppression refusée).
3. La checklist du reviewer contient la vérification des tests retirés.

Source : rétrospective kanban-etape-3-agents, validée le 2026-11-21.
