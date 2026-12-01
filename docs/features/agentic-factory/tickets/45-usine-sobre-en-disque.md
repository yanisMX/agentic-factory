# 45: l'usine ménage le disque

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
La machine de l'utilisateur a peu de stockage. Pendant `interface` (kanban-agent), le disque s'est rempli : 55 Go de dossiers temporaires de pytest, dont des copies du dépôt avec `node_modules` faites par des tests. Pytest garde aussi les 3 derniers passages (environ 700 Mo chacun ici), à chaque `make check` du garde.

- Le garde lance ses commandes (make, pytest) avec `PYTEST_ADDOPTS` complété par `-o tmp_path_retention_policy=none` : pytest efface ses dossiers temporaires à la fin. Une valeur déjà posée par l'utilisateur est gardée.
- `factory-developer` : une copie du dépôt écrite dans un test exclut les dossiers de dépendances (`node_modules`, `.venv`, `dist`).
- `factory-developer`, `factory-reviewer`, `factory-security-reviewer` : une copie de mutation hors du dépôt relie `node_modules` et `.venv` par un lien symbolique, ne les copie jamais, et est supprimée à la fin.

## Critères
1. Une commande lancée par `runner.run` voit `-o tmp_path_retention_policy=none` dans `PYTEST_ADDOPTS`, à la suite d'une valeur existante.
2. Les trois agents portent la consigne sur les copies.

Source : demande de l'utilisateur, 2026-12-01 (« je n'ai pas beaucoup de Go de stockage »).
