**Result:** done
**Wrote:** nothing. The tree is unchanged: only `docs/journal.md` is modified, and it was already modified before my review. I deleted my scratch copy.
**Summary:** I reviewed ticket 13 (`Kind: tooling`, security boundary: the control chain). Diff: `/Users/yanismohamed/dev/agentic-factory/pyproject.toml`, `/Users/yanismohamed/dev/agentic-factory/templates/gitignore.tmpl` and `/Users/yanismohamed/dev/agentic-factory/tests/test_durcissement_contrats.py`. The feature threat model (C1 to C20 in `/Users/yanismohamed/dev/agentic-factory/docs/features/roles-multi-outils/architecture.md`) has no mitigation that depends on this ticket. C20 depends on `.factory/` being ignored, and `.factory/` is still in the template. `lint-imports` passes, with 6 contracts kept. The 66 tests of the ticket pass, run in the foreground. The ticket's `ignore_imports` cut only the `launch -> X` edges, so an indirect import through `launch` gets no extra exemption.

I ran some import probes on a scratch copy outside the repo:
- `from urllib import request` in `delegate.py` is refused. So is `import http.client`.
- `smtplib`, `ftplib`, `xmlrpc.client` in `cli.py` pass.
- `importlib`, `ctypes`, `sys` in `roles.py` pass.
- `concurrent.futures` in `tools/codex.py` passes.

These modules are outside the lists of the criteria. The contracts are a purity guard, not a runtime control: a delegated agent cannot change `make check`, which `advance` reruns. So these findings are hardening only. I found no blocking finding.

**Findings:**

## Sécurité
- [minor] [hardening] `pyproject.toml:76-82`: the « Seul launch ouvre une connexion réseau » contract does not list `smtplib`, `ftplib`, `poplib`, `imaplib`, `xmlrpc` or `webbrowser`. I added `import smtplib` to `factory/cli.py` in a copy, and `lint-imports` stayed green (rc=0). These modules open the network through `socket`, but import-linter does not see this, because an external package is a leaf. Fix: add them to the list, in a later tooling ticket.
- [minor] [hardening] `pyproject.toml:55-66`: the purity contracts of `roles`/`tools`/`prompt` do not forbid `importlib`, `ctypes` or `concurrent`. `import importlib` in `factory/roles.py` passes (rc=0), so `importlib.import_module("os")` avoids the contract. The builtin `open()` also stays outside any import contract. This is a known limit of a static guard; a ruff rule or a test that checks names could go with it.
- [minor] [secrets] `templates/gitignore.tmpl`: `.env` is ignored, but `.env.*` is not (`.env.local`, `.env.production`). The factory's own `.gitignore` has both patterns. Same point as the 13-1 review.
- [minor] [secrets] `templates/python/gitignore.tmpl` ignores neither `.env` nor `.env.*`, while `site` and `socle` ignore `.env`. This is outside criterion 4, which covers the full profile only. A python project made by `factory init` can therefore commit a `.env`, which goes against F-008.

**Open questions:**
1. Should the other network modules (`smtplib`, `ftplib`, `xmlrpc`, `webbrowser`…) and `importlib`/`ctypes` be added to the contracts? Recommendation: yes, in one later tooling ticket. This does not block ticket 13.
2. Should `.env` and `.env.*` be ignored in all the `init` templates (full, python, site, socle)? Recommendation: yes, in the same later ticket, with a `git check-ignore` test per profile.

Status: clean
