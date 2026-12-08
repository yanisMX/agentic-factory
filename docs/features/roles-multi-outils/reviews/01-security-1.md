**Result:** done
**Wrote:** rien. J'ai créé une copie de mutation dans `/private/tmp/claude-501/s/852744241382/scratchpad/sec01`, puis je l'ai supprimée.
**Summary:** J'ai relu le diff du ticket 01 (de b10f280~1 à HEAD) au regard des menaces C1 à C20. Ce ticket ne pose que des contrats import-linter et l'entrée `.factory/` dans les `.gitignore`. Il n'ajoute aucune entrée non fiable. `tests/test_contrats_et_gitignore.py` passe : 21 tests verts. Dans la copie, `import socket` dans `factory/delegate.py` rend le code 1 : le contrat refuse bien un import direct. Je ne trouve aucun bloquant. Il reste deux points de durcissement : des modules standard ouvrent le réseau sans passer par les contrats, et un projet qui existe déjà ne reçoit pas `.factory/` dans son `.gitignore`.

Status: clean

**Findings:**

## Sécurité
- [minor] [hardening] `pyproject.toml` lignes 55-74 : les contrats bloquent seulement les imports directs des modules de leur liste. Un module de la bibliothèque standard peut donc ouvrir un socket sans être refusé. Mutation dans la copie : `import http.client` dans `factory/delegate.py` rend le code 0. `import urllib.request` dans `factory/tools/__init__.py` rend aussi le code 0, et `import shutil` dans `factory/roles.py` également. Le risque est faible : ces contrats gardent l'architecture, ils ne sont pas une protection des menaces C1 à C20, et la revue humaine les complète. Correction : ajouter `http`, `urllib`, `ssl`, `asyncio`, `socketserver`, `multiprocessing` et `shutil` aux modules interdits de `roles`, `tools` et `prompt`. Ajouter aussi `http`, `urllib`, `ssl` et `socketserver` au contrat « Seul launch ouvre un socket ».
- [minor] [hardening] `factory/init.py` : un `.gitignore` qui existe déjà n'est jamais modifié. Sur un projet qui existe déjà, `.factory/` n'est donc pas ignoré, et les flux `.log` des CLI (C20) pourraient être commités. Le critère 3 ne vise que les projets neufs. La protection qui tient est le contrôle `git check-ignore` de `delegate.prepare`, au ticket 06. Ce ticket doit prouver le refus par un test passant par la CLI (F-014).
- [minor] [hardening] `templates/gitignore.tmpl` : le profil full crée maintenant un `.gitignore` neuf qui contient seulement `.factory/`, sans `.env`. Avant ce ticket, aucun `.gitignore` n'était créé : ce n'est donc pas une régression, et gitleaks reste dans `make check`. Ajouter `.env` au gabarit donnerait au socle une base plus sûre.

**Open questions:**
1. Faut-il étendre les listes de modules interdits aux modules standard qui ouvrent le réseau (`http`, `urllib`, `ssl`, `socketserver`, `asyncio`) ? Recommandation : oui, dans un ticket `tooling` (F-012), avant le ticket 05 (adaptateurs qui lisent la sortie des modèles).
2. Faut-il ajouter `.env` à `templates/gitignore.tmpl` ? Recommandation : oui, dans ce même ticket `tooling`.

Fichiers relus : `/Users/yanismohamed/dev/agentic-factory/pyproject.toml`, `/Users/yanismohamed/dev/agentic-factory/factory/init.py`, `/Users/yanismohamed/dev/agentic-factory/templates/gitignore.tmpl`, `/Users/yanismohamed/dev/agentic-factory/templates/python/gitignore.tmpl`, `/Users/yanismohamed/dev/agentic-factory/templates/site/gitignore.tmpl`, `/Users/yanismohamed/dev/agentic-factory/templates/socle/gitignore`, `/Users/yanismohamed/dev/agentic-factory/.gitignore`, `/Users/yanismohamed/dev/agentic-factory/tests/test_contrats_et_gitignore.py`.
