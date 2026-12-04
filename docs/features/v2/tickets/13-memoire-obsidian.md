# 13: mémoire Obsidian

Status: ready
Blocked by: 05
Security boundary: no

## Ce que livre ce ticket
Un coffre Obsidian `agentic-factory` dans un dépôt git privé : une note par projet (statut, décisions avec leurs raisons, lien vers le journal du dépôt), une note de leçons, une note d'idées. L'emplacement du coffre est une valeur de configuration de l'usine. La fin d'une fonctionnalité écrit le bloc de synthèse dans la note du projet, et la crée si besoin. Sans coffre configuré, l'usine le note au journal sans échouer. Les consignes de lecture du coffre vont dans l'`AGENTS.md` posé par l'usine ; l'utilisateur ajoute la même consigne à son `~/.claude/CLAUDE.md`.

User stories : 51, 52, 53, 54, 55.

## Critères
1. La fin d'une fonctionnalité ajoute la synthèse à la note du projet, et crée la note si elle manque. (critère 33)
2. Sans coffre configuré : une ligne au journal, pas d'échec. (critère 33)
3. Une commande de l'usine pose un coffre avec une note par projet, une note de leçons et une note d'idées. (critère 34)
