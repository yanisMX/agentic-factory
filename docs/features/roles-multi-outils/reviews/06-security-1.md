**Result:** done
**Wrote:** nothing. The work was read-only. The mutation copy in the scratchpad is deleted, and the working tree is the same as at the start: only `docs/journal.md` is modified, and it was modified before I began.
**Summary:** I read the ticket 06 diff from `b363c9b^` to `HEAD`: `factory/delegate.py`, `launch.py`, `runner.py`, `lock.py`, `prompt.py`, `roles.py`, `cli.py` and `tests/test_delegate.py`. I traced entry points 2, 3 and 4 of the threat model, and checked mitigations C7, C8, C10, C11, C13 and C20.
- C10, C11, C13 and C20 work and each has a test through the CLI.
- The ticket 06 code applies `env_drop` (in `LocalLauncher`), but no test covers it. I removed the filter in a copy of the repository, and the whole suite stayed green (998 passed, 2 skipped). So the protection of C7 and C8 is not proven where it actually runs.
- I also removed `roles.validate` from `delegate.prepare`. The whole suite stayed green (998 passed, 2 skipped).

Status: blocking

**Findings:**

## Sécurité
- [blocking] [missing-mitigation] `factory/launch.py` `LocalLauncher.launch`, the filter `if not any(fnmatch.fnmatchcase(key, pattern) for pattern in invocation.env_drop)`. This is entry point 2 (environment passed to a third-party CLI). The assets are the Git identifiers (`SSH_AUTH_SOCK`, `GH_TOKEN`, `GITHUB_TOKEN`) and the API keys of the other tools (C7, C8). No test checks the environment that the fake executable receives, although `tests/test_delegate.py` records it (`"env": dict(os.environ)`). Mutation: I replaced the filter with `if True`, and the whole suite stayed green (998 passed). The adapter tests (tickets 05 and 16) only check the patterns, not how they are applied. The proof that the threat model asks for ("environnement vu par le faux exécutable sans ces variables") is missing. Fix: add a test through `factory delegate` with `SSH_AUTH_SOCK`, `GH_TOKEN`, `GITHUB_TOKEN`, `FACTORY_DELEGATE_SOCKET` and another tool's key (`ANTHROPIC_API_KEY` for codex) set in the environment. It checks that they are absent from the fake executable's `env`, and that the tool's own key (`OPENAI_API_KEY`) is still there. This one goes back to the tests step.
- [minor] [missing-mitigation] `factory/delegate.py` `prepare`: the call to `roles.validate(...)` is the only check on `delegate --model`. That value goes into the argv of the CLI, into the journal and into the lock (C1: no leading dash, no newline). Mutation: I removed the call, and the whole suite stayed green (998 passed). The control holds today, but no refusal is tested through the exposed entry (F-014). Fix: add a test where `factory delegate --tool agy --model=-x` gives code 1 and the fake executable is never launched.
- [minor] [path] `.factory/` can be written by a delegated agent (entry point 4), and some writes in it follow symbolic links:
  - `run_bounded` opens `log_path` with `open("w")`, including the quota probe `tmp/<stem>.probe.log`. That file name is predictable, and `_next_n` does not count it.
  - `delegate.finish` writes the report into `.factory/delegate/`, which can itself be a link.
  - Codex writes `-o tmp/<stem>.md` after the pass ends, outside its sandbox.

  An agent can therefore make the factory truncate or overwrite a file in the home folder. I keep this minor for two reasons. First, the roles that write already run their code unsandboxed through `make check` in `advance`. Second, the read-only roles cannot write in `.factory/`: Codex runs with `-s read-only`, and agy in `--mode plan` refuses shell commands and edits. I confirm the review 06-1 finding with this nuance. Fix: refuse a link on `.factory/delegate` and `tmp/` (as `roles_store` does), and open the logs with `O_NOFOLLOW | O_CREAT | O_TRUNC` after `unlink`.
- [minor] [hardening] `factory/runner.py` `run_bounded` (C13): `killpg` only reaches the process group. A grandchild that calls `setsid` (a command started with `nohup`/`setsid` by the agent) survives the deadline and SIGTERM, and can keep writing after `advance`. SIGKILL sent to `factory delegate` itself (a background task killed hard) leaves the CLI orphaned, because it runs in its own session. Fix for later: document this residual risk under C13, or check the session (`ps -s`) after the kill.

**Open questions:**
1. Does the C7/C8 test through the CLI belong to this ticket (tests-fix) or to ticket 09? Recommendation: this ticket. `LocalLauncher`, which applies `env_drop`, is delivered here, and the fake executable already records the environment.
2. Should the `delegate --model` validation test go into the same tests-fix? Recommendation: yes. It is a single, short test, and it closes F-014 for this entry point.
