# Pipeline artifacts (agentic factory)

Single source of truth for where pipeline artifacts live, what shape they take, and who writes them. Every `factory-*` agent and every pipeline skill points here.

**The machine decides, the LLM executes.** Transitions, verdicts and commits come from `factory advance`; agents produce work and reports.

## Phases

| # | Phase | Owner | Output |
|---|-------|-------|--------|
| 1 | Spec | main session (grilling, to-spec) | `spec.md`, approved by the user |
| 2 | Architecture and tickets | `factory-architect`, then main session (to-tickets) | `architecture.md`, `tickets/` |
| 3 | Design (only with a UI) | main session with a design skill | `design.md` or `skipped` |
| 4 | Per ticket: red, green, reviews | `factory-developer` (tests step, then code step, resumed after the red commit), `factory-reviewer`, `factory-security-reviewer` | red and green commits, `reviews/` |
| 5 | Feature security review | `factory-security-reviewer` on the full diff | `reviews/final-security.md` |
| 6 | Acceptance and integration | `factory-acceptance-tester`, then `factory-integrator` | `qa-report.md`, `integration-report.md` (`Status: ready` or `blocked`), project architecture and log |
| 7 | Retrospective | main session with the user | rules added to or removed from the standards, after the user's decision |

**Light profile** (`Profile: light` in `spec.md`): phases 2 and 3 shrink to the plan inside `spec.md` and the tickets; phase 4 has no per-ticket review (security review only for `Security boundary: yes`); phases 5 and 6 become one `final-review` by `factory-reviewer` on the full diff, written to `reviews/final-review.md`; no integrator, no retrospective.

On an existing project, phase 2 starts once with "document what exists" by `factory-architect`.

## Agents

| Agent | Writes | Guard checked by `factory advance` |
|-------|--------|------------------------------------|
| `factory-architect` | documents only | — |
| `factory-developer`, phase `ready` or `tests-fix` | tests and declared skeletons | lint green, only tests and skeletons, new tests red on `AssertionError` or `NotImplementedError` |
| `factory-developer`, phase `code` | source code, `architecture.md` changes | `make check` green, no test changed since the red commit, every unplanned source file noted in `Changements d'architecture` |
| `factory-reviewer` | nothing (findings in its report) | working tree unchanged |
| `factory-security-reviewer` | nothing (findings in its report) | working tree unchanged |
| `factory-acceptance-tester` | nothing (verdict in its report) | working tree unchanged |
| `factory-integrator` | project architecture, log | — |

No agent commits, resets, stashes, switches branch or starts another agent. The main session orchestrates: `factory next <feature>` says which agent to run and what it reads; `factory advance <feature> <ticket>` checks the guard, commits and moves the ticket.

## Layout

```
GLOSSARY.md                      ← domain language (domain-modeling skill)
docs/
├── architecture.md              ← project architecture
├── standards.md                 ← project standards (phase 7, user-validated)
├── adr/NNNN-<slug>.md           ← architecture decisions
└── features/<slug>/
    ├── poc-brief.md
    ├── spec.md                  ← phase 1
    ├── architecture.md          ← phase 2, with threat model and factory-skeleton block
    ├── design.md                ← phase 3
    ├── state.json               ← written by factory advance only
    ├── tickets/NN-<slug>.md     ← phase 2
    ├── reviews/NN-<n>.md        ← phase 4, one file per review cycle
    ├── reviews/NN-security-<n>.md
    ├── reviews/final-security.md ← phase 5
    ├── reviews/final-review.md  ← light profile, replaces phases 5 and 6
    └── qa-report.md             ← phase 6
```

`<slug>` is kebab-case, chosen once in phase 1. Create files lazily.

## Status line

| Artifact | Values |
|----------|--------|
| poc-brief, spec, architecture, design | `draft` → `approved` (design may be `skipped`) |
| ticket | `draft` → `ready` → `in-progress` → `done`, or `blocked` |
| review | `clean` or `blocking` |
| qa-report | `pass` or `fail` |

Only the main session sets `approved`, after the user said yes. A ticket's `Status:` changes **only** through `factory advance`; editing it by hand is detected as tampering.

## Ticket file

```markdown
# NN: <title>

Status: ready
Blocked by: NN, NN            ← or "None"
Spec stories: 3, 4, 7
Security boundary: yes | no   ← yes adds a security review to the ticket
Kind: feature | tooling | docs  ← optional, feature by default

## What to build
## Acceptance criteria
- [ ] Criterion, observable from outside the code
## Seams under test
## Notes
```

## Skeleton declaration

The feature `architecture.md` lists, in one fenced block, the source files the developer may create as skeletons in its tests step:

````
```factory-skeleton
src/module.py
```
````

A skeleton holds only functions and methods whose body is an optional docstring then `...` or `raise NotImplementedError`, empty error classes, classes of skeleton methods, and imports. Fields, enums, constants and module statements are refused.

## Green-ahead tests

A new test may pass at once (characterisation of existing behaviour) only with `@pytest.mark.factory_green_ok(reason="...")`. The reviewer checks every marker.

## state.json

Written only by `factory advance`, committed with the work. Never edit it.

```json
{"feature": "<slug>", "tickets": {"03": {"phase": "code", "security_boundary": true,
  "review_cycles": 0, "security_cycles": 0, "attempts": 0}}}
```

Phases: `ready`, `code`, `review`, `security-review`, `tests-fix`, `done`, `blocked`. Three blocking reviews or three refused passes block the ticket for a human decision.

## Commits

Created only by `factory advance`, never by an agent. Subject `factory(NN): <phase> — <title>`, trailers:

```
Factory-Agent: factory-developer
Factory-Ticket: NN
Factory-Feature: <slug>
Factory-Phase: red | green | tests-fix-<n> | review-<n> | security-<n> | attempt-<n> | blocked
               | final-security-<n> | qa-<n> | integration-<n>   (Factory-Ticket: final)
Factory-Tokens: <n>        (optional, from the agent's completion notification)
Factory-Duration-Ms: <n>   (optional)
```

A pass without `Factory-Tokens` or `Factory-Duration-Ms` counts as unknown in `factory stats`, never as 0.

## Review file

Read-only agents return their findings in their report; the main session writes them verbatim to the expected file, then runs `factory advance`.

```markdown
# Review NN, cycle <n>

Status: clean | blocking

## Standards et spec
- [blocking|minor] [<category>] [tests] <finding, with file and line>

## Sécurité
- [blocking|minor] [<category>] <finding>
```

One finding per line. `[tests]` marks a blocking finding that targets the tests: the ticket goes back to the tests step, with a fresh `factory-developer`. `Status: blocking` requires at least one `[blocking]` finding, `clean` none. Categories are short words (`bug`, `spec`, `tests`, `injection`, `secrets`…), counted by `factory stats`.

A finding is **blocking** when it is a correctness bug, a violation of a `[hard]` standard, a missing or wrong spec requirement, or blocking under the `security-threat-model` rubric. Smells, scope notes and defense-in-depth hardening are `minor`.

## Agent report

```markdown
**Result:** done | blocked | needs-input
**Wrote:** <paths>
**Summary:** 3 to 5 lines.
**Findings:** review agents only, in the review line format.
**Open questions:** numbered, each with a recommended answer (or "None").
```
