# 11: factory install pour Codex et agy

Status: in-progress
Blocked by: 09
Spec stories: 14, 15
Security boundary: yes

## What to build
Les rôles délégués lisent les mêmes skills que leurs sous-agents Claude. `factory install` lie les skills de l'usine dans les dossiers de skills de Codex et d'agy quand ces outils sont installés, pose le hook `pre-bash` d'agy, et guide l'approbation unique du hook de Codex. Il ne touche jamais aux identifiants ni à la configuration de ces outils.

## Acceptance criteria
- [ ] 1. Avec `~/.codex` présent, chaque skill de l'usine est lié dans `~/.codex/skills/<skill>` ; avec `~/.gemini` présent, dans `~/.gemini/config/skills/<skill>`. Sans ces dossiers, rien n'est créé. `--dry-run` affiche sans rien écrire.
- [ ] 2. `~/.codex/auth.json`, `~/.codex/config.toml`, les fichiers d'identifiants et de réglages d'agy ne sont jamais modifiés ni supprimés. (menace C19)
- [ ] 3. `~/.gemini/config/hooks.json` absent : il est créé avec le seul hook `pre-bash` de l'usine pour agy. Présent et différent : il n'est pas modifié, et `install` affiche le bloc à ajouter.
- [ ] 4. Le hook de Codex est posé dans un fichier propre à l'usine, et `install` affiche la marche à suivre pour l'approuver une fois dans Codex ; jamais `--dangerously-bypass-hook-trust`.
- [ ] 5. `~/.agents/skills` n'est jamais touché.

## Seams under test
`factory install --home <faux dossier personnel>` avec de faux `.codex` et `.gemini`.

## Notes
Architecture : `install.py`, menace C19 ; questions ouvertes 2 et 11.

Revues 09-1 et 09-security-1, à appliquer ici :
- Déplacer derrière `ToolAdapter` les détails propres à chaque outil du hook (`_SHELL_TOOLS`, condition `FACTORY_DELEGATE` d'agy).
- Avec le format réel du hook enregistré, vérifier les autres outils d'agy qui agissent sur un processus (envoi d'entrée à une commande en cours) : `_SHELL_TOOLS` n'en reconnaît qu'un.
- Étendre `gitops.cli_config_fingerprint` à tout `.codex/` et tout `.agents/` (skills, règles, workflows), avec une empreinte bornée en taille qui ne suit pas les liens.

Revue 09-security-2 : vérifier qu'agy `--sandbox` interdit l'écriture dans `.git/` (référence des empreintes dans `.git/factory/snapshot.json`). Sinon, noter le risque résiduel dans C2, C6 et C12 pour la revue de sécurité finale.
