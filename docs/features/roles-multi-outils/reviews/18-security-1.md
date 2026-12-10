**Result:** done
**Wrote:** nothing. The working tree is unchanged (`docs/journal.md` was already modified before my run). I deleted my scratch copy (`/private/tmp/claude-501/s/852744241382/scratchpad/sec18`).
**Summary:**

Status: blocking

I reviewed the diff from 5b8ab2b^ to e8264a1 (red commits 5b8ab2b and 8e6105f, green commit e8264a1) against threats C2, C6, C13, C18 and C19. Without `CODEX_HOME`, the 3 test files of the ticket pass: 95 tests.

**Entry points I traced:**
- **Codex hook input to `factory-hook`.** It is read through `tool_name` and `hook_reads_tool_call=False`. The command is shlex-quoted and then JSON-encoded in `codex_hooks_text`.
- **`~/.codex/hooks.json` and `~/.gemini/config/hooks.json`.** Both are now in `cli_config_fingerprint`, with the exec bit counted and a link counted by its text. A refusal message names both paths.
- **`roles set` and `roles reset --project`.**
  - The folder is opened with `O_NOFOLLOW|O_DIRECTORY`.
  - The file is checked with `stat` and `follow_symlinks=False`, then read with `read_text_safe(dir_fd=…)`.
  - The temporary file is created with `O_EXCL|O_NOFOLLOW` and a random name, then moved with `os.replace` through `dir_fd`.
  - A `.factory` that is a link, a broken link or a file is refused.
  - So C13 holds.
- **`install`.** `_unsafe` refuses a tool folder that resolves under `~/.agents`, a link on the way to the skills folder, and a skills folder that is a plain file. `_own_file` never writes over an existing file or link. So C19 holds within `--home`.

**The blocking defect: `$CODEX_HOME` escapes `--home`.**

`factory/install.py:110` reads `$CODEX_HOME` even when `install` gets `--home <fake folder>`. The test suite does not clear this variable: the only autouse fixture, in `tests/conftest.py:44`, removes only `FACTORY_VAULT`. Of the install tests, only `tests/test_hook_codex.py` clears it.

I proved it with `CODEX_HOME=<scratch>/realcodex` and a user skill `skills/tdd/SKILL.md` placed there:
1. I ran `tests/test_install_outils.py::test_critere_1_les_skills_sont_lies_dans_codex_et_agy`.
2. The user's `tdd` folder was moved into the pytest temp folder (`…/pytest-810/…/home/.claude/agentic-factory-backup/…/.codex/skills/tdd/SKILL.md`). Pytest deletes that folder later.
3. A link to the pytest temp folder took its place. The run also left a `hooks.json` and 20 skill links in the "real" Codex folder.
4. 9 tests failed in `test_install_outils.py`, `test_install.py` and `test_install_cli_launcher.py`.

The same thing happens with `factory install --home <tmp>` when the user's shell sets `CODEX_HOME`. The orchestrator's safety rule ("always `--home`") then no longer protects the machine.

**Findings:**

## Sécurité
- [blocking] [path] factory/install.py:110: `install --home <dossier>` lit quand même `$CODEX_HOME` et écrit dans le vrai dossier de Codex (`hooks.json`, liens de skills). Il y déplace aussi un skill homonyme de l'utilisateur vers une sauvegarde sous le faux dossier, donc il le perd. Sous `make check`, si `CODEX_HOME` est posé, les tests d'installation (`tests/test_install_outils.py`, `tests/test_install.py`, `tests/test_install_cli_launcher.py`) font de même : prouvé dans le scratchpad, skill `tdd` déplacé dans un dossier temporaire de pytest. Correctif : une fixture autouse dans `tests/conftest.py` retire `CODEX_HOME` (comme `FACTORY_VAULT`, ticket v2-13). `install` n'utilise `$CODEX_HOME` que si `--home` est le vrai dossier personnel, ou si ce dossier est sous `--home` ; sinon il ignore Codex avec une note. Un test pose `CODEX_HOME` hors du faux dossier et vérifie qu'il reste identique octet pour octet.
- [minor] [hardening] factory/roles_store.py:105: `_delegation_held` rend False sur un `lock.json` illisible (`ValueError`/`KeyError`), donc l'écriture est permise. Le fichier est sous `.git/`, que le hook protège, et l'empreinte `roles_config` reste la garantie. Refuser l'écriture sur un verrou illisible serait plus cohérent avec C13. (Déjà noté en 18-1.)
- [minor] [bypass] factory/gitops.py:181: l'empreinte ne couvre que `hooks.json`. `~/.codex/config.toml` porte l'approbation (`[hooks.state…] trusted_hash`) et l'activation des hooks. Un agent hors sandbox (Claude Code, agy) qui le modifie rend le hook Codex inactif aux passages suivants, sans refus. Le hook n'est qu'une prévention et `advance` reste la garantie. Il faut l'écrire comme risque résiduel de C6 dans `architecture.md`, ou ajouter ce fichier à l'empreinte.
- [minor] [missing-mitigation] factory/tools/codex.py:29: avec `requires_delegate_env = True`, le hook ne filtre que si Codex transmet `FACTORY_DELEGATE` au processus du hook. L'enregistrement du 2026-12-10 ne le prouve pas. Si Codex nettoie cet environnement, le hook reste vert et ne fait rien. À vérifier au prochain enregistrement réel, puis à noter dans `tests/fixtures/tools/README.md`. Ce README dit encore « Hook de Codex : non enregistré », ce qui est périmé.
- [minor] [hardening] factory/gitops.py:195: `_entry(hook)` sur les hooks de l'utilisateur est hors du `try`. Un `hooks.json` illisible fait planter `next`/`advance` avec une trace (échec fermé, donc pas de contournement). Il faut le même `OSError` → `ConfigTooBig` que pour le parcours. (Déjà noté en 18-1.)

**Open questions:**
1. Quand `--home` est donné, `install` doit-il ignorer `$CODEX_HOME` ? Recommandation : oui, sauf si `$CODEX_HOME` se résout sous `--home`. Sinon il ignore Codex avec une note. `--home` est la porte de test et de sécurité de la machine, et le critère 5 reste vrai pour une installation réelle.

Relevant files: /Users/yanismohamed/dev/agentic-factory/factory/install.py, /Users/yanismohamed/dev/agentic-factory/tests/conftest.py, /Users/yanismohamed/dev/agentic-factory/tests/test_install_outils.py, /Users/yanismohamed/dev/agentic-factory/factory/gitops.py, /Users/yanismohamed/dev/agentic-factory/factory/roles_store.py, /Users/yanismohamed/dev/agentic-factory/factory/tools/codex.py, /Users/yanismohamed/dev/agentic-factory/tests/fixtures/tools/README.md
