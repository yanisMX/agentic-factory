**Result:** done
**Wrote:** Nothing. This review is read-only. I deleted my scratch folder (`/private/tmp/claude-501/s/852744241382/scratchpad/fsec2`). The working tree is unchanged: only `docs/journal.md` is modified, and it was already modified before my run.
**Summary:**

Status: clean

**The blocking finding from the first final review is fixed.**
- Codex no longer receives `-o`, on a new pass or on a resume (`factory/tools/codex.py:41-46`).
- `LocalLauncher` calls `adapter.outcome(events, run.returncode, None)` (`factory/launch.py:94`). So it no longer reads any file from `.factory/delegate/tmp/`. The report is the last `agent_message` of the stdout stream, and it still goes through `clean_report` (C10).
- No other adapter uses `last_message_path`. The only thing left is the `mkdir` of `tmp/`.
- Entry point 4 is no longer crossed: Codex writes nothing at the predictable path, and the factory reads nothing there.

**Ticket 20 opens no new hole.**
- `finish` writes the report with `safe_io.write_text_atomic` (mkstemp, then `os.replace`), after it checks the links on `.factory`, `delegate`, `tmp` and `pending`.
- The `<stem>-scratch` link is refused before launch.
- `agy.reset_from_probe` filters values with `fromisoformat`.

**Entry points traced again:**
- `prepare` refuses a `delegate`/`tmp` link. I checked that a link in place of `.factory` itself is also refused, because `git check-ignore` exits with 128 ("au-delà d'un lien symbolique").
- `conversations.json` is read through `safe_io.read_json_safe`.
- `parse_reply` (socket path) checks types and sizes.
- The raw log is opened with `O_EXCL|O_NOFOLLOW`.

**Evidence:**
- I ran `tests/test_delegate.py` and `tests/test_adaptateurs_outil.py` in the foreground: 140 passed.
- I ran one mutation, in a copy of `git ls-files` only (no `.git/`, `.venv` linked): `-o` put back on the first-pass Codex argv. Both criterion 1 tests failed:
  - `test_critere_1_ticket_20_codex_argv_sans_o_en_premier_passage_et_en_reprise`
  - `test_critere_1_ticket_20_delegate_ne_passe_pas_le_fichier_o_a_codex`
- Reviews 20-1 and 20-security-1 already ran the mutations for criteria 3, 5, 6 and 7.

The minor findings already accepted in the first review stay as they were.

**Findings:**

## Sécurité
- [minor] [hardening] /Users/yanismohamed/dev/agentic-factory/factory/tools/agy.py:99 and /Users/yanismohamed/dev/agentic-factory/factory/launch.py:161 : `datetime.fromisoformat` (Python 3.12) accepts a NUL byte after a complete date (`"2026-12-11T10:00:00Z\x00[2J"` is accepted). It also accepts a fractional part of any length. Criterion 6 says that a value with a control character does not enter the `factory delegate` message. That is not quite true for NUL. ESC and the other control characters are refused, so I see no realistic attack in a terminal. Fix: also refuse `_CONTROL` (`[\x00-\x1f\x7f]`) and a length over 64 in `reset_from_probe` and `parse_reply`, and add a test case `"...Z\x00"`.
- [minor] [cost] /Users/yanismohamed/dev/agentic-factory/factory/launch.py:94 : on the local path, the report from the stream has no size limit. The socket path limits it to `MAX_REPORT` (1 MiB). The source is now Codex's own stdout, not a file the agent can write, so there is no realistic attack path. Fix: truncate or refuse above `MAX_REPORT` in `finish`, so both launchers follow the same rule.
- [minor] [hardening] /Users/yanismohamed/dev/agentic-factory/factory/tools/base.py:32 : the comment still says "fichier de -o (Codex)". It should say what `architecture.md` says: no longer read by the tools, kept for `spec_sha256`. Reviews 20-1 and 20-security-1 already raised this.
- [minor] [path] /Users/yanismohamed/dev/agentic-factory/factory/launch.py:64 : `last.parent.mkdir` does not refuse a link on `tmp` inside `LocalLauncher` itself. `prepare` refuses it first (`delegate.py:87-89`), so there is no path today. A future Studio broker should keep this check, or `LocalLauncher` should repeat it. Review 20-security-1 already raised this.

**Open questions:**
1. Should the `_CONTROL` and 64-byte filter go into `reset_from_probe` now, or in a later ticket? Recommendation: later ticket, or the integration pass. It does not block, because only NUL gets through and NUL has no effect in a terminal.
