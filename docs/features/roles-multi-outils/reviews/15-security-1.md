**Result:** done
**Wrote:** nothing. I worked read-only and deleted my copy (`/private/tmp/claude-501/s/852744241382/scratchpad/sec15`). I did not touch the other files already in the scratchpad.

**Summary:** Ticket 15 has no blocking security defect. I reviewed the diff `e7c0b16..HEAD`: `/Users/yanismohamed/dev/agentic-factory/pyproject.toml`, the four `.gitignore` templates under `/Users/yanismohamed/dev/agentic-factory/templates/` and `/Users/yanismohamed/dev/agentic-factory/tests/test_contrats_complets.py`.
- The ticket's entry points are two: import code written by an agent, checked by `lint-imports`, and the `.gitignore` that `factory init` creates. The assets are the `.env` secrets (C16, C20, F-008) and the separation of network access (C7, C14).
- `lint-imports` keeps its 6 contracts. The 64 tests in `test_contrats_complets.py` pass.
- I replayed 4 changes in a copy outside the repository:
  - `import xmlrpc.client` in `factory/shots.py`: the "Seul launch ouvre une connexion réseau" contract breaks.
  - `import importlib.util` in `factory/tools/base.py`: the "roles et tools sont purs" contract breaks.
  - `import urllib.request` in `factory/launch.py`: the contract holds (criterion 5).
  - `import asyncio` in `factory/shots.py`: no contract breaks (see the first minor finding).
- In all four templates, `!.env.example` comes after `.env.*`. So `.env`, `.env.local` and `.env.production` stay ignored, and `.env.example` is committed. The factory repository's own `.gitignore` already ignores `.env` and `.env.*`.

**Findings:**

## Sécurité
- [minor] [hardening] pyproject.toml, contract "Seul launch ouvre une connexion réseau": `asyncio` (`open_connection`) and `multiprocessing.connection` can still open a connection in any `factory` module other than `roles`, `tools` and `prompt`. Proven by a change: `import asyncio` in `factory/shots.py` keeps the 6 contracts. No current module imports them, so this is not a real attack path today. Fix: add `asyncio` to the network contract's forbidden modules, with an exemption for `launch`, in a tooling ticket.
- [minor] [bypass] The import contracts only see static imports. Code that uses `__import__("smtplib")` or `builtins` in a module other than `roles`, `tools` or `prompt` gets past them. This is a known limit of the tool: `open()` is already out of scope in the ticket notes. Code review and `advance` remain the safeguard.
- [minor] [secrets] Now that `.env.example` is committed in every profile, F-008 depends on what it contains. `templates/site/env.example` has only variable names with empty or dummy values. Already noted in reviews 15-1 and 15-2.

**Open questions:** None

Status: clean
