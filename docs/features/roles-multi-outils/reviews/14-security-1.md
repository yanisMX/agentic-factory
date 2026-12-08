**Result:** done
**Wrote:** none
**Summary:** J'ai relu la sécurité du ticket 14, du commit d4d3ec7~1 jusqu'à HEAD af28fc3. J'ai vérifié chaque point d'entrée touché par le ticket : les arguments de `factory roles set`/`reset` (`--project` en double, durée, modèle et effort), les fichiers `config.toml` de l'usine et du projet lus par `factory roles` et `factory next`, et la valeur passée à `vault.set_config`. Pour la menace C13, la durée est bornée à 1440 minutes dans `roles.validate`, que `set` et `resolve` appellent tous les deux. Pour C1, `set_config` refuse maintenant les caractères de contrôle : on ne peut plus injecter de saut de ligne dans `config.toml`. Un fichier illisible et un `roles` qui n'est pas une table donnent « Refusé : … » sans traceback. `tests/test_durcissement_roles.py` passe : 43 tests. J'ai rejoué 4 mutations dans une copie hors du dépôt, et chacune a mis des tests au rouge :
- J'ai retiré le refus des liens symboliques : 4 tests au rouge.
- J'ai remplacé la borne de 1440 minutes par 10**12 : 4 tests au rouge.
- J'ai retiré le refus de deux `--project` différents : 2 tests au rouge.
- J'ai réduit le filtre de `set_config` au seul caractère NUL : 2 tests au rouge.

J'ai supprimé la copie. L'arbre de travail est inchangé : seul `docs/journal.md` était déjà modifié.

Status: clean

**Findings:**

## Sécurité
- [minor] [path] /Users/yanismohamed/dev/agentic-factory/factory/roles_store.py, `_write` : le refus des liens symboliques ne regarde que le dernier élément du chemin (`config.toml`). Un agent délégué peut écrire dans `.factory/` (point d'entrée 4). Il peut donc remplacer `<projet>/.factory` par un lien vers le dossier d'un autre outil, par exemple `~/.codex`. Le prochain `factory roles set|reset --project` écrit alors dans `~/.codex/config.toml`. Cela ne permet pas d'injecter un contenu choisi : le bloc écrit est validé, et le TOML est relu avant l'écriture. L'actif touché est la configuration d'un autre outil, et l'atteinte reste limitée. Correctif : refuser aussi l'écriture quand `path.parent` est un lien symbolique, ou contrôler `path.resolve()` contre le dossier attendu. Noter le cas sous C13 ou C19. (Ce point reste des reviews 14-1 et 14-2.)
- [minor] [hardening] /Users/yanismohamed/dev/agentic-factory/factory/roles_store.py, `_write` : il reste une fenêtre de type TOCTOU entre `path.is_symlink()` et `path.write_text(...)`. Il n'y a pas de chemin d'attaque réaliste : il faudrait un processus concurrent du même utilisateur pendant une commande lancée à la main. Correctif possible : ouvrir le fichier avec `os.open(..., O_NOFOLLOW)`.
- [minor] [hardening] /Users/yanismohamed/dev/agentic-factory/factory/vault.py, `set_config` : la fonction accepte U+2028 et U+2029. Il n'y a pas d'injection TOML, mais un terminal peut afficher ces caractères comme un saut de ligne. (Ce point reste des reviews 14-1 et 14-2.)

**Open questions:**
1. Faut-il refuser aussi un dossier `.factory` qui est un lien symbolique, dans un ticket suivant ? Réponse recommandée : oui. Il suffit d'un contrôle `path.parent.is_symlink()` dans `_write`, avec un test CLI pour `set` et pour `reset` et une ligne sous C13 dans `architecture.md`. C'est un ticket `Kind: code` court, qui peut être groupé avec le contrôle de U+2028 et U+2029.
