**Result:** done
**Wrote:** nothing. The review was read-only. I deleted the mutation copy (`/private/tmp/claude-501/s/852744241382/scratchpad/sec06`). In the tree, only `/Users/yanismohamed/dev/agentic-factory/docs/journal.md` is modified, as at the start.
**Summary:** I reviewed ticket 06 again after 06-security-1, mainly the diff `9749f71..HEAD` (tests-fix-1 `bfe101a`, green `dc8b4d3`). That diff touches `factory/delegate.py`, `factory/runner.py` and `tests/test_delegate.py`. I traced entry points 2, 3 and 4 again, and checked C1, C7, C8, C10, C11, C13 and C20.
- **Tests:** `tests/test_delegate.py` passes: 29 passed.
- **Former blocking finding (C7/C8):** it is fixed. In a copy of the sources, I replaced the `env_drop` filter of `LocalLauncher` with `if True`, and the new test goes red.
- **Other mutations that turn a test red:**
  - remove `roles.validate` from `prepare`: 1 failed (F-014 is closed for `--model`);
  - remove the `is_symlink` check: 1 failed.
- **Mutations that leave every test green:** `unlink` replaced with `pass` in `run_bounded.drain`: 29 passed. Flags set back to `O_CREAT | O_TRUNC` without `O_NOFOLLOW`: 29 passed. This confirms the minor finding of 06-2.
- **`.factory` replaced by a link before the pass:** I checked by hand that `git check-ignore` then fails ("au-delà d'un lien symbolique"), so `prepare` refuses the pass.
- I find no blocking defect.

Status: clean

**Findings:**

## Sécurité
- [minor] [missing-mitigation] `factory/runner.py` `run_bounded.drain`: no test covers `log_path.unlink(...)` or `os.open(... O_EXCL | O_NOFOLLOW ...)`.
  - These lines are the fix for the minor `[path]` finding of 06-security-1. The entry point is 4 (`.factory/` written by the agent), and the asset is a file outside the project.
  - Two mutations each leave the 29 tests green.
  - The same gap is already noted by 06-2 and moved to ticket 10.
  - Fix: add a `run_bounded` test that puts a link at `log_path` pointing to a file that contains "intact". The test checks that the target still contains "intact" and that the log is a regular file.
- [minor] [path] The link check is done only in `delegate.prepare`. During the pass, an agent can replace `.factory/delegate` or `tmp/` with a link.
  - `finish` then follows that link when it deletes and rewrites `<feature>-<ticket>-<n>.md`.
  - Codex follows it when it writes `-o`.
  - The file name is fixed by the factory, so I keep this minor. It confirms 06-2.
  - Fix (ticket 10): run the link check again at the start of `finish`, or check that `report_path.parent.resolve()` stays under `project/.factory`.
- [minor] [hardening] `factory/runner.py` `drain`: if `os.open` fails (link put back between `unlink` and `open`, which gives `FileExistsError` or `ELOOP`), the read thread stops without a message.
  - Nothing reads the CLI output anymore. The CLI blocks on a full pipe until the deadline, and the pass ends as an error or a timeout.
  - Only the agent's own pass suffers, and the duration bound still holds.
  - Fix: catch the error, kill the group and return an explicit error.
- [minor] [tests] `tests/test_delegate.py` `test_critere_7_et_8_env_du_faux_executable_sans_identifiants_git_ni_cles_des_autres_outils` does not check `FACTORY_DELEGATE_SOCKET`. Review 06-security-1 asked for it. Setting it makes `from_env` choose the `SocketLauncher`, which is not built yet. Fix in ticket 10: check that this variable does not reach the CLI.

**Open questions:**
1. Should these minor findings be fixed in this ticket? Recommendation: no. The ticket can move forward. Ticket 10 (socket launcher) already has the notes on links and on `run_bounded`. Add the `drain` error case and the `FACTORY_DELEGATE_SOCKET` check to it.
