# Sorties réelles des CLI d'agent (ticket 00 de roles-multi-outils)

Enregistrées le 2026-12-08 avec codex-cli 0.174.0 et agy 1.5.25, par des prompts d'une ligne dans un dépôt jetable. Chemins remplacés : `/work/projet` (dossier du projet), `/work/scratch`, `/home/user`.

**Écrites à la main** (formes déduites des messages connus, à remplacer par le premier vrai journal) : `codex/quota.jsonl`, `agy/quota.jsonl`.

## Codex (`codex exec --json`)

| Fichier | Commande | Constat |
|---|---|---|
| `success.jsonl` | `codex exec --json -s read-only -C <projet> -o <fichier> -` | `thread.started.thread_id` = identifiant de conversation. Usage dans `turn.completed.usage` (`input_tokens`, `cached_input_tokens`, `output_tokens`, `reasoning_output_tokens`). `-o` écrit le dernier message. Code 0. |
| `resume.jsonl` | `codex exec resume <id> --json -c sandbox_mode="read-only" -c approval_policy="never" -` | Même `thread_id` ; le contexte est gardé. |
| `command.jsonl` | lecture seule, commandes `cat` et `git status` | Événements `item.started` / `item.completed` de type `command_execution` (`command`, `aggregated_output`, `exit_code`). Les lectures passent en lecture seule. |
| `readonly-adddir.jsonl` | `-s read-only --add-dir <scratch>` | **`--add-dir` n'ouvre pas l'écriture sous `read-only`** : « Operation not permitted ». Un reviewer ne peut pas rejouer une mutation (question ouverte 5 : noter « mutation non rejouée : sandbox »). |

Sans `-c approval_policy="never"`, Codex avertit sur la sortie d'erreur que la configuration demande une approbation humaine, et rejette les demandes. Toujours passer `approval_policy="never"`.

Hook de Codex : enregistré le 2026-12-10. Il lit `~/.codex/hooks.json`, au format JSON de Claude Code ; la fixture est `codex/hook-input.json`. L'approbation est demandée au premier lancement, et toute modification de l'entrée la redemande. La transmission de `FACTORY_DELEGATE` au processus du hook n'est pas encore prouvée.

## Antigravity (`agy -p --output-format stream-json`)

| Fichier | Commande | Constat |
|---|---|---|
| `success.jsonl` | `agy -p "<prompt>" --output-format stream-json` | `init.conversation_id`. Texte dans `step_update.text_delta`. Fin : `result` avec `status` (`SUCCESS`), `response`, `duration_seconds`, `num_turns`, `usage` (`input_tokens`, `output_tokens`, `thinking_tokens`, `cache_read_tokens`, `total_tokens`). |
| `resume.jsonl` | `--conversation <id>` | Même `conversation_id`, contexte gardé, `num_turns` cumulé. |
| `plan.jsonl` | `--mode plan` | **Toute commande shell est refusée, même en lecture** (`result.denied_actions` : `Bash`). Agy en mode plan ne peut donc pas lancer les tests : à éviter pour un reviewer qui doit exécuter. |
| `hook-project.jsonl`, `hook-input.json` | hook `PreToolUse` dans `<projet>/.agents/hooks.json`, au format de Claude Code | Le hook reçoit `hookEventName`, `cwd`, `toolCall.name` (`run_command`), `toolCall.args.CommandLine`. Il refuse par le code 0 et `{"decision":"deny","reason":"..."}`. **`--settings` refuse la clé `hooks`** (« unknown setting »). Le fichier de hooks du projet est modifiable par l'agent : prévention seulement, la garantie reste `advance`. |
| `usage.json` | `agy usage --json` | Quota par groupe de modèles (`groups[].buckets[]` : `window`, `remaining_fraction`, `reset_time` en UTC), sans consommer de quota. |
| `stdin-ndjson.jsonl` | `agy --input-format stream-json --output-format stream-json -p ""`, entrée `{"event":"user","message":{"role":"user","content":"..."}}` | **Le prompt passe par l'entrée standard** (invisible pour `ps`). `-p ""` est requis ; sans `--input-format`, un prompt vide est refusé. Reprise possible avec `--conversation`. |
