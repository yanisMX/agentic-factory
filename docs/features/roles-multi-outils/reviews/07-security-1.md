**Result:** done
**Wrote:** nothing. I worked read-only. I created the FIFO test folder in the scratchpad and then deleted it. The working tree is unchanged: only `docs/journal.md` is modified, and it was already modified at the start.
**Summary:** I reviewed the diff of ticket 07, from 965694e~1 to HEAD: `/Users/yanismohamed/dev/agentic-factory/factory/conversations.py`, `/Users/yanismohamed/dev/agentic-factory/factory/delegate.py` and `/Users/yanismohamed/dev/agentic-factory/tests/test_conversations.py`. I checked them against threat model C3, C11 and C13 and against entry point 4 (`.factory/`, which the delegated agent can write).
- **C3 is covered.** A forged ID in `conversations.json` is checked with `valid_conversation_id`, a UUID `fullmatch`, before it goes into `resume_id`. `check_ids` in `invocation` stays as a second barrier. The ID goes after `resume`, `--resume` or `--conversation`, never at the head of argv. The criterion 4 tests go through the CLI with `--model=x`, `-1`, `UUID\n--yolo` and `""`. They check the argv, the log line and that the entry is replaced.
- **The resume rule cannot be forged.** It depends on the last factory commit (`gitops.factory_commits`), not on the agent's file. So after a blocking review, a forged entry still gives a new conversation.
- **The 07-1 and 07-2 symlink fixes hold.** `_read` refuses a link, and `_write` uses `mkstemp` then `os.replace`.
- **Tests:** `tests/test_conversations.py` passes, 63 tests green.
- **One new blocking point.** `_read` opens `conversations.json` without checking that it is a regular file. A FIFO left there by the agent makes `factory delegate` hang with no time limit, which gets past the bound of C13. I reproduced it: `conversations.load` on a FIFO did not return before `SIGALRM` fired after 4 s (exit 142).

Status: blocking

**Findings:**

## Sécurité
- [blocking] [cost] `factory/conversations.py:46` (`_read`): `path.read_text()` opens `.factory/delegate/conversations.json` without checking the file type.
  - **Cause:** a delegated developer (Codex `workspace-write`, agy `--mode auto --sandbox`) can run `mkfifo .factory/delegate/conversations.json` during its pass.
  - **Hang in the same pass:** `finish` then hangs forever in `conversations.save` → `_read`. This happens after the CLI ends, so it is outside `run_bounded`. The report is already written, but `delegate` never returns its code. The orchestrator waits for a background notification that never comes.
  - **Hang in the next pass:** `prepare` (`conversations.load`) also hangs before any launch.
  - **Impact:** this gets past the time bound of threat C13 ("passage bloqué", 1440 minutes at most). Ticket 06 guards against this case for the Codex last message (`launch.py:73`, `last.is_file()`), but this new read does not.
  - **Reproduced:** `load` on a FIFO did not return before `SIGALRM` fired after 4 s.
  - **Fix:** open with `os.open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK)`. Then check `stat.S_ISREG(os.fstat(fd).st_mode)`, and treat anything else as "no conversation". Read at most a bounded size, for example 1 MiB, and treat anything bigger as empty.
  - **Test to add, through the CLI:** the fake executable creates a FIFO at `conversations.json` during the pass. `delegate` still ends with code 0, with a time limit in the test, and the conversation is saved.
- [minor] [path] `factory/delegate.py`, `finish`: it does not re-check that `.factory/delegate` is still a real folder before `conversations.save`. Since `mkstemp` was added, swapping the folder for a link can only create or replace a file named `conversations.json` in another folder. It can no longer write into an existing file. This was already noted in 07-3. It should be handled in the final security review, together with the report written by `finish`.

**Open questions:**
1. Should the file-type check (regular file, no link, bounded size) become one shared helper for every read of a `.factory/` file? Ticket 08 will read `pending/<feature>-<ticket>.json`, which can also be written by the agent. Recommendation: yes. Add one function in `delegate` or in a small adapter module, use it here, and have ticket 08 reuse it. This avoids repeating the same finding at each new read.
