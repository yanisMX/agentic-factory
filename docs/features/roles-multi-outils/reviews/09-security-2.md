**Result:** done
**Wrote:** rien, je suis en lecture seule. L'arbre de travail est inchangé, sauf `docs/journal.md`, que `factory next` avait déjà modifié.
**Summary:** J'ai relu le modèle de menaces (C2, C5, C6, C12, C18) et le diff du ticket 09, de b1b31ce~1 à HEAD. Je me suis arrêté sur le correctif du bloquant de 09-security-1 (6f8e4ab, 1e98142, 1340155).
- Le contournement en deux passages est fermé. `snapshot.take` (`/Users/yanismohamed/dev/agentic-factory/factory/snapshot.py:40-62`) reprend `roles_config`, `cli_config` et `git_meta` de l'instantané précédent du même ticket. Un changement fait pendant un passage refusé reste donc refusé.
- Le seul autre moyen de changer de ticket est un passage accepté, ou un ticket bloqué. Un ticket bloqué arrête `next` (`next_step.py:50-52`) et demande une décision humaine.
- Le FIFO est refusé dans `roles_store._read`, et `RecursionError` est attrapée dans le hook.
- `tests/test_lecture_seule_et_hooks.py` et `tests/test_advance_passage_delegue.py` passent : 87 tests, lancés au premier plan.
- J'ai rejoué 2 mutations dans une copie hors du dépôt, supprimée ensuite. Retirer la reprise de `roles_config` met au rouge les 2 tests « reste refusée » : la mutation est attrapée. Comparer le ticket seul, sans la fonctionnalité, laisse la suite verte : voir le constat mineur.

Status: clean

**Findings:**

## Sécurité
- [minor] [hardening] [tests] factory/snapshot.py:44 : aucun test ne prouve la partie « même fonctionnalité » de la clé `same`. Avec `previous.ticket == ticket` à la place de `(previous.feature, previous.ticket) == (feature, ticket)`, les 43 tests du fichier restent verts. Le risque est faible : la clé seulement plus large ne fait que garder une référence plus ancienne. Correctif : un test CLI qui lance `next` sur une autre fonctionnalité au même numéro de ticket.
- [minor] [hardening] factory/snapshot.py:41 et C12 : la référence des empreintes vit dans `.git/factory/snapshot.json`, et rien ne contrôle son intégrité. Un agent délégué qui peut écrire dans `.git/` peut donc contourner C2 et C6 de trois façons : réécrire `roles_config` ou `git_meta`, supprimer le fichier (`previous` vaut alors `None`, et `take` reprend l'état courant), ou lancer lui-même `factory next` sur une autre fonctionnalité pour remettre la référence à zéro. Le hook n'interdit que des sous-commandes git, pas `factory`. Ce chemin existait avant le ticket 09, qui n'aggrave rien. Avec Claude Code, le hook protège `.git/factory`. À ma connaissance (non vérifié ici), Codex en `workspace-write` garde `.git` en lecture seule. Pour agy, la seule prévention est le hook. Or ce hook n'est pas encore branché (ticket 11), et `.agents/hooks.json` est modifiable par l'agent. Correctif : vérifier au ticket 11 ou 12 qu'agy `--sandbox` interdit l'écriture dans `.git/`. Sinon, noter ce risque résiduel dans C12 et C2.
- [minor] [hardening] factory/roles_store.py:24-31, factory/roles_store.py:100-108, factory/gitops.py:130-138 : la lecture passe par `read_text` après un `is_file()`. Elle n'a pas de borne de taille et n'utilise pas `O_NONBLOCK`. Deux effets possibles :
  - Un fichier énorme posé par l'agent fait tout lire en mémoire à `advance`.
  - Un échange entre le test et la lecture (TOCTOU) peut glisser un FIFO. Il faut pour cela un processus survivant (risque résiduel C13).
  Correctif : passer par `safe_io.read_text_safe`, qui existe déjà (borne de 1 Mio, `S_ISREG`, `O_NOFOLLOW | O_NONBLOCK`), et donner une empreinte distincte à un fichier illisible.
- [minor] [hardening] Constat déjà fait en 09-1, 09-2 et 09-security-1 : `CLI_CONFIGS` (factory/gitops.py:124) ne couvre que `.codex/config.toml` et `.agents/hooks.json`. Le suivi est prévu aux tickets 11 et 12.
- [minor] [hardening] Constat déjà fait en 09-2 : `next` démarre quand même un passage après un refus. Ce passage peut tourner sous une table ou un `.codex/config.toml` préparés par l'agent. La protection tient : aucun résultat ne sera accepté tant que le changement reste en place. Mais un passage moins confiné peut encore avoir des effets de bord avant le refus. Correctif : `next` refuse de démarrer quand l'empreinte courante diffère de la référence gardée.

**Open questions:**
1. Faut-il ajouter à `next` un contrôle précoce des empreintes protégées ? Recommandation : oui, dans un ticket de suivi (ticket 12 ou nouveau ticket). Il évite qu'un passage tourne sous une configuration préparée par l'agent, et qu'une tentative soit brûlée quand l'utilisateur change la table au milieu d'un ticket.
2. Qui vérifie qu'agy `--sandbox` interdit l'écriture dans `.git/factory/` ? Recommandation : l'orchestrateur, au ticket 11, avec l'enregistrement du hook. Si agy peut écrire dans `.git/`, il faut noter un risque résiduel dans C2, C6 et C12, et la revue de sécurité finale le jugera.
3. Faut-il `--ignore-rules` pour Codex ? Recommandation : non pour l'instant, comme le dit l'architecture.
