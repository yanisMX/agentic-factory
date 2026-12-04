# 04: journal du projet

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Un journal `docs/journal.md` dans le dépôt du projet, en ajout seul. La CLI y écrit une ligne par événement : `next`, `advance`, refus, revue. `factory log "<note>"` ajoute une note. Chaque ligne suit le même format : date et heure, outil et modèle, ticket, phase, action, état. L'outil et le modèle viennent d'options de la CLI ou de variables d'environnement, sinon `inconnu`. Une ligne pointe vers le commit ou la revue au lieu de recopier les détails. Le journal ne contient jamais de secret.

User stories : 22, 23, 24, 25, 26.

## Critères
1. `next`, `advance` (accepté ou refusé) et la lecture d'une revue ajoutent chacun une ligne. (critère 15)
2. Aucune ligne existante n'est modifiée par une commande. (critère 15)
3. `factory log "<note>"` ajoute une note avec l'outil et le modèle. (critère 16)
4. Sans outil ni modèle donné, la ligne dit `inconnu`.
