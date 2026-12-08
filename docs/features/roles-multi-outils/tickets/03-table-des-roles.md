# 03: table des rôles et factory roles

Status: in-progress
Blocked by: 02
Spec stories: 1, 2, 3
Security boundary: yes

## What to build
L'utilisateur assigne à chaque rôle un outil, un modèle, un effort et une durée maximale, au niveau de l'usine ou d'un projet, et voit la table en vigueur. Sans réglage, chaque rôle reste sur claude-code. La table vit dans `config.toml` de l'usine et dans `.factory/config.toml` du projet ; une section du projet remplace toute l'entrée de l'usine pour ce rôle. Le même ticket corrige `vault.set_config`, qui écrit aujourd'hui sa clé en fin de fichier et la rattacherait à la dernière section TOML.

## Acceptance criteria
- [ ] 1. `factory roles` affiche une ligne par rôle : rôle, outil/modèle, effort, durée, source (défaut, usine, projet). `--json` donne la même table en JSON. (spec critère 1)
- [ ] 2. `factory roles set <rôle> <outil> [--model M] [--effort E] [--timeout-minutes N]` écrit la section `[roles.<rôle>]` de l'usine ; avec `--project P`, celle de `P/.factory/config.toml`. Les autres clés et sections restent intactes. (spec critère 2)
- [ ] 3. Un rôle inconnu, un outil hors de claude-code, codex, agy, un effort non admis pour l'outil ou une durée ≤ 0 sont refusés avec un message, fichier inchangé. (spec critère 2)
- [ ] 4. Un modèle ou un effort hors du motif `[A-Za-z0-9._:/-]{1,100}` (saut de ligne, guillemet, crochet) est refusé, fichier inchangé. (menace C1)
- [ ] 5. Sans aucune table, chaque rôle vaut claude-code, modèle et effort par défaut, 60 minutes, source « défaut » ; la suite existante reste verte. (spec critère 3)
- [ ] 6. Une section du projet remplace toute l'entrée de l'usine pour ce rôle : aucun champ de l'usine ne s'y mêle.
- [ ] 7. `factory roles reset <rôle> [--project P]` retire la section du rôle ; le rôle retombe sur le niveau inférieur.
- [ ] 8. `vault.set_config` écrit une clé de premier niveau avant le premier en-tête de table : après un `factory roles set`, `factory vault init` puis la lecture du coffre donnent la bonne valeur.

## Seams under test
CLI de l'usine (`factory roles`, `roles set`, `roles reset`) avec un `XDG_CONFIG_HOME` temporaire ; `roles.resolve` et `roles.validate` en table de cas.

## Notes
Architecture : `roles.py`, `roles_store.py`, formes de données. Valeurs d'effort : agy `low, medium, high, xhigh, max` ; Codex et Claude Code d'après leur aide (constante `tools.EFFORTS`). Le modèle reste un texte libre (question ouverte 4).
