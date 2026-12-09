**Result:** done
**Wrote:** rien. J'ai travaillé en lecture seule. J'ai fait la copie de mutation dans `/private/tmp/claude-501/s/852744241382/scratchpad/sec07-mut` (sans `.git` ni `.venv`), puis je l'ai supprimée. Aucun processus ne reste. L'arbre est inchangé : seul `docs/journal.md` est modifié, et il l'était déjà au début.
**Summary:** J'ai relu le diff du ticket 07, de 965694e~1 à HEAD. J'ai lu de près le travail fait depuis 07-security-1 : `/Users/yanismohamed/dev/agentic-factory/factory/safe_io.py`, `/Users/yanismohamed/dev/agentic-factory/factory/conversations.py` et `/Users/yanismohamed/dev/agentic-factory/factory/delegate.py` (`prepare`, `finish`). Je les ai vérifiés contre C3, C11, C13 et le point d'entrée 4 (`.factory/`, que l'agent peut modifier).
- **Bloquant FIFO de 07-security-1 corrigé.** `read_text_safe` ouvre le fichier avec `O_NOFOLLOW | O_NONBLOCK`, exige `S_ISREG` et borne la lecture à 1 Mio. `write_text_atomic` crée le temporaire avec `mkstemp` puis fait `os.replace`.
- **C3 tient toujours.** `valid_conversation_id` contrôle l'identifiant avant `resume_id`, et `invocation` garde son `ValueError` en deuxième barrière. La décision de reprendre vient de `gitops.factory_commits` et non du fichier de l'agent. Un identifiant non validé venant de la sortie de la CLI est enregistré tel quel, mais il est validé à la relecture suivante.
- **Tests :** `tests/test_conversations.py` passe, 66 tests verts.
- **Mutation rejouée (F-016) :** sans `O_NONBLOCK`, les 2 tests FIFO passent au rouge (`test_revue_securite_07_1_une_fifo_posee_pendant_le_passage_ne_bloque_pas_delegate`, `..._avant_le_passage_se_lit_comme_vide`).
- **Nouveau point, mineur :** un JSON très imbriqué fait planter `delegate` par une `RecursionError`. Je l'ai reproduit. Le passage s'arrête en erreur, avec une trace de pile, mais il ne bloque pas.

Status: clean

**Findings:**

## Sécurité
- [minor] [cost] `/Users/yanismohamed/dev/agentic-factory/factory/conversations.py`, `_read` : `json.loads` n'attrape que `ValueError`.
  - **Cause :** l'agent délégué peut écrire `"[" * 500000` (moins de 1 Mio) dans `.factory/delegate/conversations.json`.
  - **Effet :** `load` lève alors `RecursionError` (reproduit). `prepare`, ou `finish` après l'écriture du rapport, s'arrête avec une trace de pile et un code non nul.
  - **Pourquoi mineur :** l'arrêt est borné, il n'y a pas de blocage. L'agent ne gagne aucun nouveau pouvoir : il peut déjà faire échouer son passage, et faire refuser le passage suivant avec un lien sur `.factory/delegate`.
  - **Correction :** attraper aussi `RecursionError` (et lire le fichier comme « pas de conversation »), avec un test de `load`. Le ticket 08 lira `pending/*.json` de la même façon : il doit faire pareil.
- [minor] [path] `/Users/yanismohamed/dev/agentic-factory/factory/delegate.py`, `finish` : ce point est déjà noté en 07-3, 07-security-1 et 07-4. `finish` ne revérifie pas que `.factory` et `.factory/delegate` sont encore de vrais dossiers avant `report_path.write_text` et `conversations.save`.
  - **Pourquoi mineur :** avec `mkstemp` et `os.replace`, l'agent ne peut plus écraser le contenu d'un fichier par un lien. Il peut au plus créer ou remplacer un fichier appelé `conversations.json` ou `<feature>-<ticket>-<n>.md` dans un autre dossier.
  - **Suite :** à traiter à la revue de sécurité finale, avec `run_bounded`.

**Open questions:**
1. Faut-il déplacer le `json.loads` protégé (`ValueError` et `RecursionError`) dans `safe_io`, par exemple avec une fonction `read_json_safe`, pour que les tickets 08 et 17 la réutilisent ? Recommandation : oui. Il faut ajouter une note au ticket 08 hors pipeline, comme pour la note 07-security-1, pour ne pas retrouver le même point à chaque nouvelle lecture.
