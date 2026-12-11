**Result:** done
**Wrote:** nothing. The working tree is unchanged: only `docs/journal.md` is modified, and it was already modified before my run. I deleted my scratch folder (`/private/tmp/claude-501/s/852744241382/scratchpad/fsec`).
**Summary:**

Status: blocking

I read the threat model (C1 to C20, entry points 1 to 6), the security reviews 01 to 19, and the source diff `98780acb599f..HEAD` (37 files under `factory/`, `templates/`, `skills/`, `agents/`). I traced every entry point.

Most controls hold:
- `roles set` (C1, C13).
- The `.factory/` files read through `safe_io` (conversations, pending, config).
- `pending` and the protected snapshot (C12).
- Conversation ids (C3) and the argv of each tool (C4, C7, C8).
- The broker client (C14, C15) and `factory-hook --tool` (C18).

One entry point does not hold: the last-message file of Codex (`-o`), under `.factory/delegate/tmp/`. It is the only file in `.factory/` that `factory` reads without `safe_io`.

Proof: I ran `LocalLauncher` with a fake `codex` in the scratchpad. During the pass, the fake planted a symlink at the `-o` path, pointing to a "secret" file. The report came back `ok` with the secret file's text.

Targeted tests, run in the foreground: `tests/test_delegate.py` and `tests/test_advance_passage_delegue.py` pass (77 tests).

Mutation, in a copy made from `git ls-files` only: I removed the `S_ISREG` check in `safe_io.read_text_safe`. `test_note_07_read_text_safe_refuse_une_fifo_qui_a_un_ecrivain_et_des_donnees` then fails. So point 5c of the brief now has a test.

**Findings:**

## Sécurité
- [blocking] [path] /Users/yanismohamed/dev/agentic-factory/factory/launch.py:87 : `last.read_text()` follows a symlink and has no size limit. The file is `.factory/delegate/tmp/<feature>-<ticket>-<n>.md`, which a Codex agent in `workspace-write` can write (entry point 4). The name is predictable, and it is in the argv after `-o`.
  - Proven: during the pass, the agent replaces the file with a symlink to a file of the user. The report (`ok`) then holds that file's text. With a link to a very large file, the report has no size limit.
  - Likely, but not checked (I cannot run the real `codex`): Codex writes `-o` itself, after the turn and outside its sandbox. If it follows the link, which is what `std::fs::write` does, the model writes text it chooses into any file of the user (`~/.zshrc`, `~/.codex/config.toml`). That escapes the Codex sandbox, and with it C7 (network cut off) and C5.
  - Affected: the developer role under Codex, through the table or `--tool codex`. A read-only reviewer cannot write the link.
  - Fix: stop passing `-o`. The report is already in the stream (last `item.completed` / `agent_message` event, read by `events`). At the very least, read through `safe_io.read_text_safe` (`O_NOFOLLOW`, 1 MiB limit), and move the file to a folder the sandbox cannot write.
  - Test: a fake `codex` plants a link at the `-o` path. Then the report must not hold the target's text, and the target must stay unchanged byte for byte. Then a mutation that removes the fix.
- [minor] [hardening] /Users/yanismohamed/dev/agentic-factory/factory/delegate.py:285 : `report_path.unlink()` then `write_text()` (without `O_EXCL`/`O_NOFOLLOW`) leaves a window between the two calls. An orphan `setsid` process can plant a link there. This is the residual risk already accepted under C13. Fix: `safe_io.write_text_atomic`.
- [minor] [hardening] /Users/yanismohamed/dev/agentic-factory/factory/tools/agy.py:97-99 : `reset_at` from the `agy usage --json` probe is not checked as ISO before it goes into the message of `factory delegate` (stderr of the orchestrator). The socket path (`parse_reply`) does check it. Fix: the same `datetime.fromisoformat` check and control-character filter.
- [minor] [hardening] /Users/yanismohamed/dev/agentic-factory/factory/launch.py:66 : `mkdir` of `scratch_dir` follows a `<stem>-scratch` link that was planted earlier. The only effect is the destination of the read-only reviewer's mutation copies, and its sandbox already blocks writes there.
- [minor] [missing-mitigation] note 1, agy (C2, C6, C12): it is not verified that `--sandbox` protects `.git/`, and agy's process tools other than `run_command` do not go through `pre-bash`. Accepted residual risk: the hook is prevention only. agy protects `.git` in every mode (changelog), and the guarantee stays `advance` (`meta_fingerprint`, HEAD, branch, stash, `info/exclude`, `git_meta` kept for the same ticket). Documented in C2, C6 and C12. Does not block.
- [minor] [missing-mitigation] note 3, Codex. Accepted residual risks, documented (architecture, ticket 18). None blocks:
  - (a) `~/.codex/config.toml` is outside the fingerprint. Only the prevention by the Codex hook is at risk, and adding the file would cause false refusals.
  - (b) It is not proven that Codex passes `FACTORY_DELEGATE` to the hook process. If it does not, the Codex hook does nothing. Check this at the next real recording and update `tests/fixtures/tools/README.md`.
  - (c) `$CODEX_HOME` is read again at each run: this fails closed, and an agent cannot change the orchestrator's environment.
- [minor] [hardening] note 4, /Users/yanismohamed/dev/agentic-factory/factory/lock.py:46-65 : a bad `deadline`, naive and aware dates mixed together, or deeply nested JSON give a traceback, and there is no size limit. This fails closed, and the file is under `.git/factory/`, which the hook and the Codex and agy sandboxes protect. Accepted. Fix later through `safe_io.read_json_safe` plus a check of `deadline`.
- [minor] [tests] note 5:
  - (a) Fixed: `safe_io.write_text_atomic` closes the descriptor if `fdopen` fails (lines 54-58).
  - (b) Fixed: `finish` checks the links on `.factory`, `delegate`, `tmp` and `pending` again (delegate.py:258-265).
  - (c) Tested: the `S_ISREG` mutation turns the FIFO test red.
  - Nothing left.
- [minor] [tests] note 6 : no isolated test for the slug check in `pending._path`. The `..` case is covered through `advance` (file outside the project left intact). Accepted.
- [minor] [tests] note 7 : the "code 1 → `factory advance`" link of the template is not tested, and the `reset` case of the malformed lock starts without a config file. No security impact. Accepted.
- [minor] [hardening] note 8 : the Claude Code relay has no real smoke test, and for a read-only role it has no sandbox (only the agent's tool list, the `pre-bash` hook and `advance`). Accepted. Documented in the README, for the user to do.

**Open questions:**
1. Open question 12, the broker entry point for Studio (`prepare(..., for_broker=True)`). It does not block this feature: there is only a client here (`SocketLauncher`), not a broker. Recommendation: decide before Studio builds the broker. Allow it only when `delegated_n == n` in the protected snapshot. Take the orchestrator's home folder from Studio's configuration, never from the request, so the request carries no path chosen by the client.
2. Fix for the blocking finding: drop `-o` (report taken from the stream), or keep `-o` with `safe_io` and a folder the sandbox cannot write? Recommendation: drop `-o`. The `agent_message` event is already parsed. This removes both the factory's read and Codex's write through the link, and needs no assumption about how Codex behaves.
