# 18: branchement du hook Codex et durcissement de l'installation

Status: in-progress
Blocked by: 11
Spec stories: 14, 15
Security boundary: yes
Kind: code

## What to build
Finir le ticket 11, d'après les revues 11-1, 11-2 et 11-security-1. Le hook `pre-bash` de l'usine tourne aussi sous Codex, par `~/.codex/hooks.json`. Les fichiers de hook de l'utilisateur entrent dans l'empreinte de l'instantané. `factory install` ignore, avec une note, toute disposition qui le ferait écrire hors du dossier de l'outil.

## Acceptance criteria
- [ ] 1. Le hook `pre-bash` de l'usine pour Codex vit dans `~/.codex/hooks.json` (format JSON de Claude Code, événement `PreToolUse`, matcher `Bash`), comme pour agy : fichier absent, `install` le crée ; présent et différent, `install` ne le modifie pas et affiche le bloc à ajouter. `~/.codex/factory.config.toml` n'est plus écrit, et l'adaptateur ne passe pas `-p factory`. Le hook Codex exige `FACTORY_DELEGATE` (`requires_delegate_env = True`), pour ne pas gêner les sessions Codex de l'utilisateur.
- [ ] 2. La fixture `tests/fixtures/tools/codex/hook-input.json` est l'entrée réelle enregistrée (voir Notes) ; les tests du hook Codex la rejouent. La marche d'approbation affichée par `install` dit : lancer `codex` une fois, accepter le hook quand Codex le demande ; toute modification de l'entrée redemande l'approbation.
- [ ] 3. `~/.gemini/config/hooks.json` et `~/.codex/hooks.json`, modifiés, créés ou supprimés entre `next` et `advance`, font refuser le passage, avec le chemin dans le message.
- [ ] 4. `factory install` ignore l'outil, avec une note, quand `~/.codex` ou `~/.gemini` se résout sous `~/.agents`, ou quand le dossier de skills de l'outil est un fichier ordinaire. `~/.agents` reste identique octet pour octet. (menace C19)
- [ ] 5. `factory install` écrit dans `$CODEX_HOME` quand cette variable est posée.
- [ ] 6. `roles set` et `roles reset` n'écrivent jamais hors de `<projet>/.factory`, même si ce dossier devient un lien entre le contrôle et l'écriture : le dossier est ouvert par descripteur (`O_NOFOLLOW | O_DIRECTORY`), le temporaire et `os.replace` passent par `dir_fd`. Ils refusent aussi d'écrire quand un verrou de délégation est tenu. (menace C13)

## Seams under test
`factory install --home <faux dossier personnel>` ; CLI `next` puis `advance` avec un hook utilisateur modifié ; `factory-hook pre-bash --tool codex` sur la fixture enregistrée.

## Notes
Enregistrement réel fait le 2026-12-10 avec l'utilisateur (Codex 0.174, approbation unique, jamais `--dangerously-bypass-hook-trust`) :
- Codex lit ses hooks dans `~/.codex/hooks.json` et `<projet>/.codex/hooks.json`, au format JSON de Claude Code ; le matcher `*` a déclenché le hook, et `tool_name` vaut `Bash` pour l'outil shell.
- L'approbation est notée par Codex dans `~/.codex/config.toml`, section `[hooks.state."<fichier>:pre_tool_use:<i>:<j>"]`, avec un `trusted_hash` : changer l'entrée redemande l'approbation.
- Entrée reçue : `session_id`, `turn_id`, `transcript_path`, `cwd`, `hook_event_name` = `PreToolUse`, `model`, `permission_mode`, `tool_name` = `Bash`, `tool_input.command` (texte), `tool_use_id`. Version nettoyée à copier en fixture : `/private/tmp/claude-501/s/852744241382/scratchpad/codex-hook-input.json`.
- Format de refus non enregistré : garder celui de Claude Code (code 2, raison sur stderr), puisque l'entrée est identique.

Revues 11-2 et 11-security-1, à appliquer ici :
- Remplacer le test `tool == "agy"` de `hook._is_shell_tool` par un champ de l'adaptateur (par exemple `hook_reads_tool_call`).
- Le test du critère 5 du ticket 11 cherche le texte de la note « outil ignoré », pas une sortie non vide.
- Tester que la marche d'approbation de Codex ne s'affiche qu'à la création du fichier (mutation `if True:` restée verte en 11-2).
- L'empreinte de `cli_config_fingerprint` inclut le bit exécutable des fichiers.

Revues 17-1 et 17-security-1, à appliquer ici :
- Corriger la phrase de C13 sur la course du dossier, d'après le critère 6.
- Le plafond `CLI_MAX_FILES` compte aussi les dossiers ordinaires (`dirnames`).
- Le parcours de `cli_config_fingerprint` rattrape une `OSError` (fichier retiré pendant le parcours) et rend un refus nommé.
- `cli._drift_refusal` : une seule garde au lieu de trois conditions répétées.

