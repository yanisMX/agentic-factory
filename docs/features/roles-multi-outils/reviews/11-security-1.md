**Result:** done
**Wrote:** rien (revue en lecture seule)
**Summary:** J'ai relu tout le diff du ticket 11 (`041c62c^..HEAD`), en partant des points d'entrée `factory install --home`, de l'entrée JSON de `factory-hook` et de `cli_config_fingerprint`. J'ai comparé le diff aux menaces C2, C6, C12, C18 et C19. Les 43 tests des deux fichiers du ticket passent. J'ai rejoué 3 mutations dans une copie hors du dépôt, supprimée depuis, et chacune met des tests au rouge :
- M1 écrase un fichier de hook qui diffère : 2 tests des critères 3 et 4 passent au rouge.
- M2 retire la condition `requires_delegate_env` : 1 test passe au rouge.
- M3 fait suivre les liens par l'empreinte : 1 test passe au rouge.

J'ai aussi essayé des cas limites dans des dossiers personnels temporaires, supprimés depuis. Un lien `~/.codex/skills/tdd` vers `auth.json` est déplacé dans la sauvegarde, et `auth.json` ne change pas. Aucun bloquant : les gardes de C19 tiennent sur chaque chemin d'écriture, car les liens ne sont jamais suivis et `_own_file` ne réécrit pas un fichier qui existe. `codex exec --help` (0.174) confirme que `-p <nom>` ajoute `$CODEX_HOME/<nom>.config.toml` par-dessus la configuration de base : le fichier du profil est donc au bon endroit. L'arbre de travail n'a pas changé : seul `docs/journal.md` reste modifié, comme avant la revue.

Status: clean

**Findings:**

## Sécurité
- [minor] [missing-mitigation] `factory/tools/codex.py` : `install` écrit le hook de Codex dans `~/.codex/factory.config.toml`, mais l'adaptateur ne passe jamais `-p factory`. Pour un passage Codex, la prévention `pre-bash` de C6 n'est donc pas encore branchée. La garantie reste l'instantané rejoué par `advance`, et la sandbox du reviewer Codex est `read-only`. Correction : un ticket nommé qui ajoute `-p factory` à l'argv, avec un test de l'argv de production (F-018). `install` ignore aussi `CODEX_HOME` : il écrit toujours dans `~/.codex`.
- [minor] [bypass] `factory/install.py` et `factory/snapshot.py` : les fichiers de hook au niveau de l'utilisateur, `~/.gemini/config/hooks.json` et `~/.codex/factory.config.toml`, ne sont pas dans l'instantané. Les fichiers du projet `.codex/` et `.agents/` y sont. Un agent délégué qui peut écrire dans son dossier personnel pourrait retirer le hook de l'usine, ou poser un hook qu'un passage suivant exécuterait. Personne n'a vérifié si la sandbox d'agy autorise l'écriture dans `~/.gemini/config`. Correction : ajouter l'empreinte de ces deux fichiers à `Snapshot.cli_config`, ou noter ce risque résiduel dans C2 et C6.
- [minor] [path] `factory/install.py` `_linked_below` : quand `~/.codex` ou `~/.gemini` est lui-même un lien, il n'est pas contrôlé. Je l'ai reproduit avec `~/.codex -> .agents/x` : `factory.config.toml` et `skills/` sont écrits dans `~/.agents/x`. Avec `~/.codex -> .agents`, l'écriture irait dans `~/.agents/skills` (critère 5). Cette disposition est peu plausible, et la revue 11-2 l'a déjà notée. Correction : ignorer l'outil quand `home / tool_dir` se résout sous `home / ".agents"`.
- [minor] [hardening] `factory/install.py` `_install_tools` : quand `~/.gemini/config/skills` est un fichier ordinaire, `install` s'arrête sur un `FileExistsError` non rattrapé. Les liens de `~/.claude` sont alors déjà posés, et les lanceurs ne le sont pas encore. Correction : ignorer l'outil et afficher une note, comme pour un lien.
- [minor] [cost] `factory/gitops.py` `cli_config_fingerprint` : aucune borne sur le nombre de fichiers ni sur la taille totale lue sous `.codex/` et `.agents/`. Un agent peut ralentir chaque `next` et chaque `advance`, mais seulement sur sa propre machine. Ce point est déjà reporté au ticket 17.
- [minor] [hardening] `factory/gitops.py` `_entry` : l'empreinte ignore les droits des fichiers. Rendre exécutable un script de hook qui existe déjà sous `.agents/` ne change pas l'empreinte. Aucun chemin d'attaque n'est démontré.
- [minor] [bypass] Rappel du risque résiduel noté dans C2, C6 et C12, que la revue de sécurité finale doit juger. Le matcher `run_command` ne couvre pas les autres outils d'agy qui agissent sur un processus. Personne n'a vérifié si agy `--sandbox` interdit l'écriture dans `.git/`.

**Open questions:**
1. Les fichiers de hook au niveau de l'utilisateur doivent-ils entrer dans l'empreinte de l'instantané ? Ma recommandation : oui, au ticket 17 ou avant la revue de sécurité finale, avec un test « hook utilisateur modifié pendant le passage → refus ».
2. Quel ticket branche `-p factory` dans l'adaptateur Codex ? Ma recommandation : le ticket qui exploite l'enregistrement réel du hook Codex, avec ce point dans ses critères d'acceptation.

Fichiers : `/Users/yanismohamed/dev/agentic-factory/factory/install.py`, `/Users/yanismohamed/dev/agentic-factory/factory/hook.py`, `/Users/yanismohamed/dev/agentic-factory/factory/gitops.py`, `/Users/yanismohamed/dev/agentic-factory/factory/tools/codex.py`, `/Users/yanismohamed/dev/agentic-factory/tests/test_install_outils.py`, `/Users/yanismohamed/dev/agentic-factory/tests/test_install_empreinte_et_hook.py`, `/Users/yanismohamed/dev/agentic-factory/docs/features/roles-multi-outils/architecture.md`
