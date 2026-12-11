Status: clean

**Result:** done
**Wrote:** rien. La revue est en lecture seule. La copie de mutation dans le scratchpad est supprimée. L'arbre est inchangé : seul `docs/journal.md` reste modifié, comme avant la revue.
**Summary:** Le ticket 05 a passé la revue de sécurité sans point bloquant.
- J'ai lu le diff de `1730bd9^` à `HEAD` : `factory/tools/{base,codex,agy,claude,__init__}.py`, plus les tests.
- J'ai suivi chaque entrée non fiable jusqu'à son usage :
  - le modèle et l'effort, validés par `roles.validate` (motif sans tiret en tête, effort dans `EFFORTS`) ;
  - `resume_id` et `session_id` ;
  - le prompt, envoyé sur l'entrée standard ou encodé par `json.dumps` ;
  - le flux de la CLI, lu par `parse` sans exception, avec un `detail` sans texte du modèle ;
  - l'entrée JSON des hooks.
- La part du ticket dans C4, C7, C8 et C18 est en place. `tests/test_adaptateurs_outil.py` passe (97 tests).
- J'ai rejoué 4 mutations dans une copie hors du dépôt, sous `PYTHONDONTWRITEBYTECODE` :
  - sandbox Codex forcée à `danger-full-access` : 5 tests rouges ;
  - motif `*_TOKEN` retiré : 3 rouges ;
  - `--dangerously-skip-permissions` ajouté à la reprise Claude : 1 rouge ;
  - motif `prefix + "?*" + suffix` retiré de `env_drop` : la suite reste verte (premier constat ci-dessous).

**Findings:**

## Sécurité
- [minor] [missing-mitigation] `factory/tools/base.py` `env_drop` : si on retire le motif `prefix + "?*" + suffix`, la suite reste verte. Ce motif retire les variables qui prolongent le nom de la clé de l'outil (`OPENAI_ORG_API_KEY`, `ANTHROPIC_ADMIN_API_KEY`). Aucun test ne prouve cette partie de C8 et du critère 5 (F-019). Correction : ajouter un nom de ce type à `ENV_ENTREE` dans `tests/test_adaptateurs_outil.py`. Le risque reste faible : ces variables appartiennent au même fournisseur.
- [minor] [injection] `factory/tools/{codex,agy,claude}.py` `invocation` : `spec.resume_id` est placé dans l'argv sans appel à `valid_conversation_id`. Chez Codex, il suit `resume` en position libre. Un identifiant `--dangerously-bypass-approvals-and-sandbox` serait donc lu comme une option et lèverait la sandbox (C3, C4). La protection prévue arrive au ticket 07. Studio réutilisera aussi ces adaptateurs. Correction en défense en profondeur : `invocation` lève une erreur, ou ignore la reprise, si `valid_conversation_id(resume_id)` est faux. Même contrôle pour `session_id` (UUID).
- [minor] [bypass] `factory/tools/base.py` `shell_command` et `agy.hook_command` : la fonction rend `None` dans deux cas différents. Premier cas : un outil sans commande shell (à laisser passer). Second cas : un appel shell à la forme inattendue, par exemple `{"tool_input": {"command": 7}}`, ou une commande en liste. `test_critere_9_entree_sans_commande_donne_none` fige cette confusion. Le ticket 09 ne pourra donc pas appliquer « entrée illisible = refus » (critère 9, C18) sans relire le format de l'outil. Le hook Codex n'est pas enregistré. Si Codex envoie la commande en liste (argv), chaque commande passerait. Correction : distinguer « illisible » de « pas une commande shell », par une exception ou une valeur dédiée, avant le ticket 09.
- [minor] [hardening] `factory/tools/codex.py` : C7 suppose que la sandbox Codex coupe le réseau. L'argv ne l'impose pas. Si `~/.codex/config.toml` active `sandbox_workspace_write.network_access`, `git push` passe par le trousseau macOS, que le retrait de `SSH_AUTH_SOCK` et `GH_TOKEN` ne couvre pas. Correction : passer `-c sandbox_workspace_write.network_access=false`, et le prouver par un test sur l'argv de production.
- [minor] [injection] `factory/tools/claude.py` : la commande du hook est formée par `f"{spec.hook_command} factory-{spec.role}"`, puis exécutée par un shell. Si le chemin de `factory-hook` contient une espace, le hook échoue. Chez Claude Code, un hook en erreur (code autre que 2) laisse passer la commande. Correction : le ticket 06, qui construit `hook_command`, le cite avec `shlex.quote`, et un test le prouve.

**Open questions:**
1. Faut-il un quota forgé dans le journal brut ? `LocalLauncher` (ticket 06) relira `log_path`, dans `.factory/`, que l'agent délégué peut écrire. Il suffit d'y ajouter une ligne `{"type":"error","codex_error_info":"usage_limit_exceeded"}` pour obtenir l'issue `quota`, donc un refus non compté et des relances sans fin. Recommandation : au ticket 06, appeler `events` sur le flux en direct (`on_line`) et ne jamais relire le fichier. Sinon, placer le journal hors de la portée de l'agent pendant le passage.
2. Faut-il ajouter une menace sur la configuration de projet des CLI ? Codex charge `.codex/config.toml` dans un projet de confiance, et `--trust` y autorise des commandes MCP hors sandbox. agy lit `.agents/hooks.json`. Un passage qui écrit peut donc préparer un passage suivant moins confiné. Recommandation : ajouter cette menace au modèle. Au ticket 09, inclure `.codex/` et `.agents/` dans l'empreinte de l'instantané. Évaluer `--ignore-rules` pour Codex.
3. Quel est le format réel du hook `PreToolUse` de Codex : `tool_input.command` en texte ou en liste ? Recommandation : l'enregistrer avant le ticket 09, par l'approbation unique prévue, puis compléter les fixtures.
