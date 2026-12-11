Status: pass

Les 13 critères passent, avec une réserve pour les vraies CLI (voir plus bas).

Non-régression :
- `make check` est allé jusqu'au bout, en avant-plan, code de sortie 0 : 1371 passés, 2 ignorés, en 306 s. Aucune tâche de fond ne tourne.
- `git status` ne montre que `docs/journal.md` modifié. Il l'était déjà au départ, et je n'y ai pas touché.

Critères exercés à la main, avec `XDG_CONFIG_HOME` dans un dossier temporaire et sans `CODEX_HOME` :
1. Passe. `factory roles` affiche pour chaque rôle l'outil, le modèle, l'effort, la durée et la source (défaut, usine ou projet). Exemple : `developer agy/m1 high 60 min usine`, puis `reviewer codex - 60 min projet`.
2. Passe.
   - `roles set developer agy --model m1 --effort high` écrit `[roles.developer]` dans le `config.toml` de l'usine.
   - Avec `--project`, la ligne va dans `<projet>/.factory/config.toml`.
   - `roles set bogus agy` renvoie « Refusé : rôle inconnu » avec le code 1.
   - `roles set developer foo` renvoie « Refusé : outil inconnu » avec le code 1.
3. Passe. Sans table, les six rôles valent claude-code et la source est « défaut ». La suite existante est verte dans `make check`.

Critères 4 à 13, vérifiés par les tests avec de faux outils et sans lancer de vrai `codex`, `agy` ou `claude -p` :
- Critères 4 à 12 : les tests de `tests/test_next_outil.py`, `test_delegate.py`, `test_conversations.py`, `test_lecture_seule_et_hooks.py`, `test_hook_codex.py`, `test_adaptateurs_outil.py` et `test_advance_passage_delegue.py` passent. Je les ai relancés seuls : 366 passés. Ils couvrent la ligne `Outil:`, le prompt, le rapport dans `.factory/delegate/`, la lecture seule, la reprise ou la conversation neuve, l'usage, le quota avec le code 75 et son plafond, `--tool`, la durée maximale et les hooks.
- Critère 13 : passe. `factory delegate` apparaît dans `skills/factory-run/SKILL.md` et dans `templates/site/AGENTS.md.tmpl`. `tests/test_gabarit_deux_voies.py` passe.

Non vérifiable sans l'outil réel : le comportement des vrais `codex`, `agy` et `claude -p` (sandbox `read-only`, mode `plan`, reprise, détection du quota, hooks). La preuve de substitution est la fixture enregistrée dans `tests/fixtures/tools/{codex,agy}` et les tests d'adaptateurs qui la rejouent. Le relais Claude Code et le test de fumée manuel avec un ticket réel (agy en développeur, codex en reviewer) restent à faire par l'utilisateur.

Questions ouvertes : aucune.
