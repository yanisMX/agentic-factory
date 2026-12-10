**Result:** done
**Wrote:** rien. Seul `docs/journal.md` est modifié dans l'arbre, et il l'était déjà avant mon passage. J'ai supprimé la copie de mutation (`/private/tmp/claude-501/s/852744241382/scratchpad/sec18m`).
**Summary:**

Status: clean

- J'ai relu le correctif de 18-security-1, de a4a4ce1 (exclu) à 9a1a7f7. Il touche `factory/gitops.py`, `factory/install.py`, `factory/roles_store.py`, `tests/conftest.py` et la fixture README. Je l'ai jugé contre C2, C6, C13, C18 et C19.
- **Le bloquant de 18-security-1 est corrigé.** `gitops.codex_dir(home)` est maintenant le seul calcul du dossier de Codex, pour `install` et pour l'empreinte. `$CODEX_HOME` ne compte que dans trois cas : `--home` est le vrai dossier personnel, ou `$CODEX_HOME` se résout sous `--home`, ou il est égal à `--home`. Dans les autres cas, `install` ignore Codex et écrit une note. `tests/conftest.py` retire `CODEX_HOME` dans une fixture autouse, ce qui protège aussi les sous-processus des tests.
- J'ai suivi les entrées :
  - `install --home` : `codex_dir` passe ensuite par `_unsafe`, qui fait le contrôle `~/.agents` et refuse un lien ou un fichier ordinaire sur le chemin.
  - Les hooks utilisateur dans l'empreinte : un fichier illisible donne un `ConfigTooBig` nommé (échec fermé) ; un dossier qui remplace le fichier change l'empreinte.
  - `roles set` et `roles reset --project` : un `lock.json` illisible fait maintenant refuser l'écriture.
- Je n'ai pas lancé le `make check` complet. Les 4 fichiers de tests du ticket passent (113 tests), sans `CODEX_HOME` dans mon shell. J'ai rejoué une mutation dans une copie des seuls fichiers suivis : remplacer la condition de `codex_dir` par `if True:` fait échouer 2 tests (`test_critere_5_codex_home_hors_du_faux_dossier_*`). La revue 18-3 a déjà fait passer au rouge les mutations sur la branche « vrai dossier personnel », sur la fixture autouse et sur le repli fail-open du verrou.
- J'ai essayé de tester des cas de `lock.json` mal formé par la CLI. Le hook de l'usine a refusé d'écrire sous un dossier `.git` dans le scratchpad. Je ne l'ai pas contourné. Le constat mineur ci-dessous vient donc de la lecture du code, pas d'un essai.

**Findings:**

## Sécurité
- [minor] [hardening] factory/roles_store.py:105 : `_delegation_held` rattrape `OSError`, `ValueError` et `KeyError`, mais pas `AttributeError` ni `TypeError`. Un `lock.json` qui contient `[]` ou `"since": 1` lève l'une de ces deux erreurs dans `lock.read`. `roles set` et `roles reset` s'arrêtent alors avec une trace, et non avec le refus nommé « verrou illisible ». L'échec reste fermé : rien n'est écrit, et le fichier est sous `.git/`, que le hook protège. Correctif : ajouter `AttributeError` et `TypeError` au même `except`, ou faire valider la forme dans `lock.read`.
- [minor] [hardening] factory/gitops.py:178 : `user_hook_files` relit `$CODEX_HOME` à chaque appel. Si la variable diffère entre `next` et `advance`, le passage est refusé pour un faux changement. L'échec est fermé et un agent ne peut pas changer l'environnement de l'orchestrateur, donc ce n'est pas un contournement. Cela mérite une ligne dans `architecture.md`. (Déjà noté en 18-1.)

**Open questions:** None.

Fichiers concernés : /Users/yanismohamed/dev/agentic-factory/factory/gitops.py, /Users/yanismohamed/dev/agentic-factory/factory/install.py, /Users/yanismohamed/dev/agentic-factory/factory/roles_store.py, /Users/yanismohamed/dev/agentic-factory/factory/lock.py, /Users/yanismohamed/dev/agentic-factory/tests/conftest.py, /Users/yanismohamed/dev/agentic-factory/tests/test_codex_home_et_durcissement.py
