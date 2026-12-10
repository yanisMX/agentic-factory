# 18: branchement du hook Codex et durcissement de l'installation

Status: ready
Blocked by: 11
Spec stories: 14, 15
Security boundary: yes
Kind: code

## What to build
Finir le ticket 11, d'après les revues 11-1, 11-2 et 11-security-1. L'adaptateur Codex charge le profil `factory`, pour que le hook `pre-bash` de l'usine tourne aussi sous Codex. Les fichiers de hook de l'utilisateur entrent dans l'empreinte de l'instantané. `factory install` ignore, avec une note, toute disposition qui le ferait écrire hors du dossier de l'outil.

## Acceptance criteria
- [ ] 1. L'argv de production de Codex contient `-p factory` quand `~/.codex/factory.config.toml` existe, et ne le contient pas sinon. Le test lit l'argv construit par l'adaptateur (F-018).
- [ ] 2. Le format d'entrée du hook `PreToolUse` de Codex vient d'un enregistrement réel, rangé dans `tests/fixtures/tools/codex/` ; les tests du hook Codex le rejouent. Le texte de `factory.config.toml` et la marche d'approbation affichée par `install` suivent cet enregistrement.
- [ ] 3. `~/.gemini/config/hooks.json` et `~/.codex/factory.config.toml`, modifiés, créés ou supprimés entre `next` et `advance`, font refuser le passage, avec le chemin dans le message.
- [ ] 4. `factory install` ignore l'outil, avec une note, quand `~/.codex` ou `~/.gemini` se résout sous `~/.agents`, ou quand le dossier de skills de l'outil est un fichier ordinaire. `~/.agents` reste identique octet pour octet. (menace C19)
- [ ] 5. `factory install` écrit dans `$CODEX_HOME` quand cette variable est posée.
- [ ] 6. `roles set` et `roles reset` n'écrivent jamais hors de `<projet>/.factory`, même si ce dossier devient un lien entre le contrôle et l'écriture : le dossier est ouvert par descripteur (`O_NOFOLLOW | O_DIRECTORY`), le temporaire et `os.replace` passent par `dir_fd`. Ils refusent aussi d'écrire quand un verrou de délégation est tenu. (menace C13)

## Seams under test
`factory install --home <faux dossier personnel>` ; argv de l'adaptateur Codex ; CLI `next` puis `advance` avec un hook utilisateur modifié ; `factory-hook pre-bash --tool codex` sur la fixture enregistrée.

## Notes
Avant le code, l'orchestrateur fait l'enregistrement réel avec l'utilisateur : approbation unique du hook dans Codex, jamais `--dangerously-bypass-hook-trust`.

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

