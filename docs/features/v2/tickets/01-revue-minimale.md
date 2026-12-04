# 01: format de revue minimal

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Préparation. Le parseur de revue exige des catégories et un marqueur `[tests]` : 10 refus sur kanban-agent pour un rapport illisible. Le nouveau format tient en une ligne `Status: clean|blocking` puis une ligne par défaut, `- [blocking|minor] texte`. `factory stats` compte les défauts par revue au lieu des catégories. Les revues existantes de kanban-agent restent lisibles.

User stories : 17.

## Critères
1. Une revue au format minimal est lue : statut et liste des défauts. (critère 10)
2. `Status: clean` avec un défaut bloquant, ou `blocking` sans défaut bloquant, est refusé. (critère 10)
3. Une revue au format v1, avec catégorie et `[tests]`, est encore lue.
4. `factory stats` affiche le nombre de défauts bloquants par revue.
