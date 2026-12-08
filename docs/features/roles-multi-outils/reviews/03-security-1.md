**Result:** done
**Wrote:** nothing. The working tree is unchanged: only `docs/journal.md` is modified, and it was modified before this review. All temporary copies are deleted.
**Summary:** I did the security review of ticket 03, from f749c80~1 to HEAD. The files are `/Users/yanismohamed/dev/agentic-factory/factory/roles.py`, `factory/roles_store.py`, `factory/cli.py` and `factory/vault.py`.
- **Entry point 1 (`factory roles set` / `reset`, threat C1):** I traced `role`, `tool`, `--model`, `--effort`, `--timeout-minutes` and `--project` up to the TOML write.
  - `role` and `tool` are checked against a fixed list before they are used. `role` is also escaped in the regex of `_without_block`.
  - Model and effort must fully match `[A-Za-z0-9._:/][A-Za-z0-9._:/-]{0,99}`. So no newline, quote, bracket or leading `-` gets through.
  - The new text is parsed again with `tomllib` before it is written.
- **Values read from the files:** `resolve` now validates them too. So a hand-edited `.factory/config.toml` gives a clean refusal, not a value that reaches a CLI later.
- **The injection from 03-1 is fixed.** A leading `-` is now refused, and the test goes through the CLI.
- **Tests and mutation:** the 42 ticket tests pass. In a copy outside the repository, I changed `_SAFE.fullmatch` to `_SAFE.match`, which accepts `a\nb`: 4 tests turn red. I changed `<= 0` on the duration: 7 tests turn red. I checked that the copy's modules were the ones imported, then deleted the copy.
- **C2 is not checked here.** The fingerprint taken while a pass runs belongs to ticket 09. In this ticket `fingerprint` still raises `NotImplementedError`, as planned.

Status: clean

## Sécurité
- [minor] [cost] `factory/roles.py` `validate`: `timeout_minutes` has no upper limit. `factory roles set developer agy --timeout-minutes 99999999999` exits with 0 and writes the value (reproduced in a temporary `XDG_CONFIG_HOME`). Through this value, the orchestrator LLM, or an agent that edits `.factory/config.toml` before ticket 09, removes the time limit of threat C13. A very large integer can also overflow when ticket 06 converts it to seconds (`float`). Fix: set a maximum (for example 24 h) in `validate`, so it applies to both `roles set` and `resolve`.
- [minor] [path] `factory/roles_store.py` `_write`: `path.write_text` follows a symbolic link. Suppose an agent replaces `<projet>/.factory/config.toml` with a link to another tool's configuration (`~/.codex/config.toml`). Then `factory roles set --project` adds a `[roles.*]` block to that file (asset: other tools' configuration, threat C19). Fix: refuse when the target is a symbolic link (`path.is_symlink()`), or write to a temporary file and then `os.replace` it.
- [minor] [hardening] `factory/vault.py` `set_config`: this predates the ticket and is not a regression. The value escapes `\` and `"` but not control characters. A vault path that contains a newline makes `config.toml` invalid TOML, so it cannot break out to a `[roles.*]` section. Fix: refuse control characters in `value`.

**Findings:** see above.
**Open questions:**
1. Should the role duration have a maximum? Recommendation: yes, 24 h (1440 minutes), checked in `roles.validate` and noted at threat C13. The spec only gives the default of 60 minutes. A ticket 06 or 09 can add it if the user agrees.
