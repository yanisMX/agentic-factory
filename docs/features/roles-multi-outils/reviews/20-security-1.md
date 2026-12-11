**Result:** done
**Wrote:** nothing. This review is read-only. I deleted my mutation copy (`/private/tmp/claude-501/s/852744241382/scratchpad/sec20`). The working tree has not changed: `docs/journal.md` was already modified before my run.
**Summary:** The ticket 20 diff (71ad7c9..HEAD) fixes the blocking finding of `reviews/final-security.md`.

Changes I traced:
- **Codex argv:** `-o` is gone, in the first pass and in resume (`factory/tools/codex.py:41-46`).
- **Codex report:** it now comes from the last `agent_message` of the stdout stream. `factory/launch.py:94` calls `adapter.outcome(events, run.returncode, None)`. `LocalLauncher` no longer reads any file from `.factory/delegate/tmp/`.
- **Trust boundary of entry point 4 (file written by Codex in `workspace-write`):** it is no longer crossed. Neither the factory nor Codex uses the predictable path.
- **Report from the stream:** it still goes through `clean_report` (C10). The raw log is opened with `O_EXCL|O_NOFOLLOW` (`runner.py:158-159`). The agy probe log takes the same path.
- **`delegate.finish`:** it writes the report with `safe_io.write_text_atomic` (mkstemp, then `os.replace`). That closes the old `unlink()` then `write_text()` window.
- **`AgyAdapter.reset_from_probe`:** it rejects a `reset_time` that is not an ISO date. I checked that `fromisoformat` rejects `\n`, `\t` and ESC sequences, so control characters cannot reach the `delegate` message. This is the same rule as in `parse_reply`.
- **Scratch folder:** `LocalLauncher` refuses a `<stem>-scratch` that is a symlink, with the named message "dossier scratch : lien refusé".
- **Threat model:** `architecture.md` is updated (Codex argv table, interface comment, seam 4, C7, "Changements d'architecture").

Evidence:
- Targeted tests, run in the foreground: `tests/test_delegate.py` and `tests/test_adaptateurs_outil.py`, 140 passed.
- Two mutations, replayed in a copy of the tracked files only (`git ls-files`, no `.git/`, `.venv` linked):
  - I put the read of `last` back into `LocalLauncher`. `test_critere_3_ticket_20_lien_plante_a_l_ancien_chemin_ne_fuit_pas_le_secret` fails.
  - I removed the `scratch.is_symlink()` check. `test_critere_7_ticket_20_lien_a_la_place_du_dossier_scratch_est_refuse` fails.
- Review 20-1 already replayed the mutations for criteria 1, 5 and 6.

Status: clean

**Findings:**

## Sécurité
- [minor] [path] /Users/yanismohamed/dev/agentic-factory/factory/launch.py:64 : `last.parent.mkdir(parents=True, exist_ok=True)` still follows a symlink planted in place of `.factory/delegate/tmp`. On the `factory delegate` path, `test_critere_8_refus_lien_symbolique_sur_le_dossier_de_delegation` shows the link is refused before launch, so I see no realistic attack path today. The control is not inside `LocalLauncher` itself, and a future caller (the Studio broker) could skip it. Fix: apply the same `is_symlink()` refusal to `last.parent` as to `scratch`. This was also raised by review 20-1.
- [minor] [missing-mitigation] /Users/yanismohamed/dev/agentic-factory/tests/test_delegate.py:904 : the criterion 5 test checks that `os.replace` targets the report. It does not plant a link at the report path and then check that its target stays unchanged, which is the wording of the criterion. The control holds: `write_text_atomic` replaces the link without following it, and the review's mutation (`unlink` then `write_text`) turns the test red. Fix: add a link-plus-target assertion during the pass.
- [minor] [hardening] /Users/yanismohamed/dev/agentic-factory/tests/test_delegate.py:887 and :851 : the fake `codex` writes the old file only when `-o` is in the argv. So the criterion 2 and 4 tests stay green if the read of `last` comes back. The criterion 3 test catches it (mutation replayed above), so this is not a gap in the mitigation. Fix: create the file at the old path before the pass.
- [minor] [hardening] /Users/yanismohamed/dev/agentic-factory/factory/tools/base.py:32 : the comment still says "fichier de -o (Codex)". `PassSpec.last_message_path` is now unused by the tools. Align it with `architecture.md`.

**Open questions:** None.
