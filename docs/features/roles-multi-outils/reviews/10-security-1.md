**Result:** done
**Wrote:** nothing. The review was read-only. I deleted my mutation copy (`/private/tmp/claude-501/s/852744241382/scratchpad/sec10`). The only modified file in the tree is `/Users/yanismohamed/dev/agentic-factory/docs/journal.md`, which was already modified when I started.
**Summary:** Ticket 10 has no blocking security finding. I found 2 minor ones. I read the threat model (assets, entry points 1 to 6, threats C1 to C20) and the whole ticket diff (`eb30646~1..HEAD`), in `factory/launch.py`, `factory/delegate.py` and `factory/runner.py`. I traced the entry point "socket → broker": the broker's reply is untrusted data.
- **The reply cannot choose a path:** the report is written to `prepared.report_path`, which comes from the orchestrator side.
- **The reply is checked:** `parse_reply` checks types and sizes: version, status, report of 1 MiB at most, integers `>= 0` with no booleans, ISO `reset_at`, and the conversation identifier through `valid_conversation_id` (C3). The text then goes through the same `finish` as a local launch, so `clean_report` (C10) and the link checks run on it.
- **The request:** it carries no argv, no prompt and no sandbox (C14).
- **No local fallback:** every `OSError` or `BrokerError` gives code 1 and never a local launch (C15).
- **Tests:** C14 and C15 each have CLI tests with a fake broker. `tests/test_lanceur_socket.py` passes (32 passed).
- **Mutation replayed:** in a copy outside the repository, I made `SocketLauncher` fall back to `LocalLauncher` on `OSError`. Two criterion 4 tests turned red (socket absent, and an ordinary file in place of the socket).

Status: clean

**Findings:**

## Sécurité
- [minor] [bypass] `factory/launch.py` `from_env`: `if socket_path` treats `FACTORY_DELEGATE_SOCKET=""` (variable set but empty) as absent, so it launches locally. C15 says "socket défini mais absent → code 1". This is not a realistic attack: an orchestrator can also unset the variable, and in Studio the system user boundary is what keeps the credentials away. Fix: test `"FACTORY_DELEGATE_SOCKET" in env` and refuse an empty path with code 1. Add a case with the empty variable to `test_critere_4_from_env_choisit_le_socket_seulement_si_la_variable_existe`.
- [minor] [hardening] `factory/launch.py` `parse_reply`: a reply with deeply nested JSON (for example `[` repeated 200000 times, which stays under `MAX_REPLY`) makes `json.loads` raise `RecursionError`. I checked this with the project's Python. `RecursionError` is not a `ValueError`, so neither `parse_reply` nor `SocketLauncher.launch` catches it. `factory delegate` then stops with a traceback and never calls `delegate.finish`. The result stays safe: exit code 1, no report, and `advance` treats a delegation with no status as an interrupted pass. Only the broker can send this reply, and the broker is Studio, a trusted component. Fix: also catch `RecursionError` in `parse_reply` and turn it into `BrokerError`. Add a case to `MALFORMED`.

**Open questions:**
1. Open question 12 in `/Users/yanismohamed/dev/agentic-factory/docs/features/roles-multi-outils/architecture.md` is still open: the broker needs its own entry point into `delegate.prepare`. The fingerprint check of C14 only holds if the broker can compute the `PassSpec` again. Recommendation: same as reviews 10-1 and 10-2. Add `prepare(..., for_broker=True)`, which skips the nested-delegation refusal only when `delegated_n == n` and takes the orchestrator's home folder from Studio's configuration, not from the request. Decide this before Studio builds the broker.
