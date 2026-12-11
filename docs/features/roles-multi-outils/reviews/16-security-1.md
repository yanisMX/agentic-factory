**Result:** done
**Wrote:** rien (revue en lecture seule)
**Summary:** J'ai relu le diff du ticket 16, de 6a59b40~1 à HEAD : `factory/tools/base.py`, `agy.py`, `codex.py`, `claude.py`, ainsi que les tests `tests/test_durcissement_adaptateurs.py` et `tests/test_adaptateurs_outil.py`. J'ai comparé ce diff aux menaces C3, C4, C7, C8 et C18 de `docs/features/roles-multi-outils/architecture.md`.

Entrées suivies :
- `resume_id` et `session_id` : `check_ids` les contrôle par `is_uuid` (fullmatch) avant toute construction d'argv, pour les trois outils.
- Charge utile des hooks : passe par `command_arg`.
- Environnement : passe par `env_drop(own_key, keep)`.
- Flux d'agy : passe par `outcome`.

J'ai vérifié `env_drop` avec `fnmatchcase` sur 25 noms :
- Codex garde seulement `OPENAI_API_KEY` et `CODEX_API_KEY` parmi les identifiants. Il retire `CLAUDE_CODE_OAUTH_TOKEN`, `ANTHROPIC_*`, `GEMINI_API_KEY`, `OPENAI_ORG_API_KEY`, `GH_TOKEN` et `SSH_AUTH_SOCK`.
- Claude Code garde seulement `ANTHROPIC_API_KEY` et `CLAUDE_CODE_OAUTH_TOKEN`.
- agy garde seulement `GEMINI_API_KEY`.

Tests ciblés : 157 passed. J'ai rejoué deux mutations dans une copie `git archive` hors du dépôt, puis je l'ai supprimée :
- `check_ids` retiré de `claude.py` : 8 tests rouges.
- Option `network_access=false` retirée du seul chemin de reprise de Codex : 6 tests rouges.

Aucun chemin d'attaque réaliste ne reste ouvert dans ce diff. Chaque protection nommée par le ticket a un test.

Status: clean

**Findings:**

## Sécurité
- [minor] [bypass] Fichiers `factory/tools/base.py` (`command_arg`, `shell_command`) et `factory/tools/agy.py` (`hook_command`) : le cas « outil sans commande shell » se décide par l'absence de la clé, pas par le nom de l'outil. Trois entrées donnent donc `None` (on laisse passer) :
  - un `run_command` d'agy sans `CommandLine` ;
  - un `run_command` d'agy dont `args` n'est pas un objet ;
  - un payload Bash de Claude Code dont `tool_input` est une liste.

  Le constat est déjà fait en 16-1. Il reste mineur : le hook n'est pas encore branché (ticket 09), il n'est qu'une prévention, et `advance` reste la garantie (C18). Correctif au ticket 09 : refuser quand l'outil est `run_command` (agy) ou quand le matcher est `Bash`, et que la commande n'est pas un texte.
- [minor] [hardening] `factory/tools/base.py` `env_drop` : le filtre ne voit que les noms en `*_API_KEY`, `*_TOKEN` et `*_SECRET*`, en majuscules. Les variables suivantes passent à la CLI tierce : `openai_api_key` (minuscules), `GOOGLE_APPLICATION_CREDENTIALS`, `AWS_ACCESS_KEY_ID`, ou une variable qui prolonge le nom d'un identifiant gardé par un autre outil, comme `CODEX_API_KEY_2` pour Claude Code. Ce comportement existait avant le ticket, et la menace C8 ne vise que les identifiants des trois outils. À traiter plus tard : comparer sans tenir compte de la casse et ajouter `*CREDENTIALS*` et `AWS_*`.
- [minor] [missing-mitigation] Fichier `docs/features/roles-multi-outils/architecture.md`, ligne C3 du tableau des menaces : elle dit encore « sinon conversation neuve, ligne au journal ». Or `invocation` lève maintenant `ValueError`. Le « Changements d'architecture » du ticket 16 note bien ce changement, et 16-1 l'a renvoyé au ticket 07. La ligne C3 doit suivre au ticket 07 ou 06. Sinon, un `conversations.json` forgé fait échouer le passage au lieu de lancer une conversation neuve (déni de service local, sans fuite).

**Open questions:**
1. Le refus d'un identifiant de conversation forgé doit-il faire échouer le passage (`ValueError` qui remonte), ou lancer une conversation neuve avec une ligne au journal, comme le dit C3 ? Recommandation : au ticket 07, `conversations.py` filtre l'identifiant par `valid_conversation_id` avant de construire le `PassSpec`. Il revient alors à une conversation neuve avec une ligne au journal. `invocation` garde le `ValueError` comme deuxième barrière.
