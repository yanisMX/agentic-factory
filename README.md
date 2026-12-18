# Agentic Factory

*[Français](README.fr.md)*

A local, test-driven software factory for [Claude Code](https://claude.com/claude-code). Each ticket goes through a TDD cycle run by specialised agents: failing tests, code, review. **The machine decides, the LLM executes**: transitions, verdicts and commits come from tested Python code, never from an agent's good will.

> **Status: finished project (December 2026).** The factory is no longer developed. The repository stays public as a write-up: see [Retrospective](#retrospective).

## Retrospective

I built this factory to answer one question: can mechanical guardrails make agent-driven development reliable? After two versions and three real projects (factory-essai, kanban-agent and the factory itself), the answer is yes, but not at a cost that fits my use.

### What worked

- **The guardrails hold.** All 11 bypass attempts were refused, by the hook and by `advance` ([checklist](docs/features/agentic-factory/essai/controle.md)).
- **Enforced TDD finds real defects.** On kanban-agent, reviews found 28 blocking defects in tests, 9 bugs and 8 gaps against the spec.
- **The core stays small and tested.** The state machine is pure, with no I/O. The suite has 1,371 tests.
- **The log makes work readable.** Another LLM can pick up a project by reading `docs/journal.md`.

### What did not work

- **Time cost.** On kanban-agent, a ticket took about 30 active minutes. A 24-ticket feature took 12 active hours.
- **Friction.** Of 50 refused passes, about 22 came from form, not substance: review format, test skeletons, orchestration mistakes.
- **Rigidity.** Tests from the red commit are locked. When a test was wrong, it needed a manual fix. On the last feature (roles-multi-outils, 20 tickets), the log shows 31 manual test fixes for 129 accepted passes.
- **Context.** Six agents and about twenty skills loaded in every session weigh on the agent's context, even outside the factory.

v2 ([spec](docs/features/v2/spec.md)) removed part of the weight: light profile, a single final review, simpler guards. The goal of a live site in about 2 hours was never measured on a pilot site.

### Decision

I am stopping the factory. I keep its principles and drop the machinery:

- TDD and a green `make check` before each commit;
- human review before any merge, push or deploy;
- one log per project;
- short instructions in `CLAUDE.md` instead of agents and a state machine.

### Main lesson

More agents do not give a better result. A mechanical guarantee has a price: it pays off at a security boundary, not on every ticket. I now start with the simplest system, measure, and add a guardrail only when a real failure calls for it.

## Why

A single agent that "writes the code and the tests" can weaken a test to make it pass, commit unfinished work, or let the docs drift. Instructions are not enough: an agent needs guardrails it cannot bypass.

## Guarantees

| Rule | How it is enforced |
|---|---|
| Tests come before code | At the tests step, each criterion of the ticket needs a failing test that cites it (`critère N`). Tests from the red commit stay untouched until the code is green. |
| Code does not cheat on tests | At the code step, the developer may change neither a test from the red commit nor the tool configuration. |
| No agent commits | Only `factory advance` commits, after the guard. A Git snapshot catches any commit, reset, stash or branch switch. |
| Reviewers change nothing | Working tree checked unchanged after each pass. |
| Loops end | 3 refused passes or 3 blocking reviews → ticket `blocked`, human decision. |
| Irreversible steps stay human | Merge, push and deploy go through the user. |

Every guard runs twice: in the agent's stop hook (immediate feedback to the agent) and in `factory advance` (the guarantee, even if the hook format changes).

**Evidence:** 11 bypass attempts on a real project, each refused by both the hook and `advance` — see the [bypass checklist](docs/features/agentic-factory/essai/controle.md).

## How it works

```mermaid
stateDiagram-v2
    [*] --> ready
    ready --> code: red commit (tests fail)
    code --> review: green commit (make check passes)
    code --> done: light profile
    review --> security_review: clean + security boundary
    review --> done: clean
    review --> code: blocking
    review --> tests_fix: blocking on tests
    tests_fix --> code
    security_review --> done: clean
    security_review --> code: blocking
    ready --> blocked: 3 refused passes
    review --> blocked: 3rd blocking review
```

The loop, driven by the main Claude Code session:

```
factory next <feature>     → picks ticket, phase and agent; takes a Git snapshot
orchestrator (Claude)      → runs exactly that agent with that brief
stop hook                  → replays the guard; on refusal the agent fixes its work
factory advance            → replays the guard, commits (red / green / review), moves the ticket
```

Design: hexagonal. A pure core (`factory/machine.py`, a state machine with no I/O, enforced by import-linter) and thin adapters (CLI, Claude Code hook). No runtime dependencies.

## Profiles

> **The `light` profile is experimental.** Its transitions are covered by tests, but it has not yet run on a real project with real agents. The `full` profile has.

| | `full` (default) | `light` (`Profile: light` in `spec.md`) |
|---|---|---|
| New project tooling | ticket 00, run by agents | `factory init --light`: Python tooling laid out directly |
| Plan | spec, architect agent, tickets, design | `spec.md` with a Plan section, tickets, one approval |
| Per ticket | red, green, review (+ security) | red, green (+ security if `Security boundary: yes`) |
| End of feature | final security, acceptance, integration, retrospective | one `final-review` of the full diff |

For 3 tickets: about 7 agent passes in `light` instead of about 19 in `full` (estimate, not yet measured). The guarantees are the same.

## Install

Requirements: `uv`, `git`, `make`, `gitleaks`.

```bash
git clone https://github.com/yanisMX/agentic-factory.git ~/dev/agentic-factory
cd ~/dev/agentic-factory && uv sync
./install.sh --dry-run   # review what will be linked and backed up
./install.sh             # links into ~/.claude, timestamped backup of what exists
```

Then **restart Claude Code** to load the agents and skills.

## Usage

Open Claude Code **at the project root**: the agents' hook finds the project from the session folder.

```bash
~/.claude/agentic-factory-bin/factory init           # full: templates, ticket 00
~/.claude/agentic-factory-bin/factory init --light   # light: Python tooling, no agents
```

In Claude Code:

1. Full profile only: `/factory-run socle` — ticket 00 sets up the tooling (5-gate `make check`, CI).
2. For each feature: spec (`/brief` with a project contract, or `/grilling`, then `/to-spec`). After each site, `/learn` in this repository turns the lessons it wrote to the vault into factory changes, tickets (`/to-tickets`), then `/factory-run <feature>`.

At any time, without running anything: `~/.claude/agentic-factory-bin/factory next <feature>`.

Agents: `factory-architect`, `factory-developer`, `factory-reviewer`, `factory-security-reviewer`, `factory-acceptance-tester`, `factory-integrator`. Shared contract: `skills/pipeline/ARTIFACTS.md`.

## Roles and tools

Claude Code always orchestrates. Each role can be held by another tool: Claude Code, Codex (`codex`) or Antigravity (`agy`). A second model then reviews the author's work, and the load is spread over several subscriptions.

```bash
factory roles                                   # tool, model, effort, time limit and source of each role
factory roles set developer agy --model M --effort high
factory roles set reviewer codex --project .    # this project only
factory roles reset reviewer --project .        # back to the factory setting
```

- The factory table is in `$XDG_CONFIG_HOME/agentic-factory/config.toml`. A project overrides a role in `.factory/config.toml`, which Git ignores. A project entry replaces the whole factory entry for that role.
- Without a table, every role stays on Claude Code: nothing changes.
- Roles: `architect`, `developer`, `reviewer`, `security-reviewer`, `acceptance-tester`, `integrator`. Efforts: `low` to `max` (Codex also `ultra`). Time limit: 60 minutes by default, 1440 at most.
- Change the table between two tickets, never during a pass: `advance` refuses a pass during which the table changed.

When `factory next` prints a line `Outil: <tool>/<model>`, the orchestrator runs `factory delegate <feature> <ticket>` instead of a sub-agent. It builds the prompt from `agents/<role>.md`, runs the tool's CLI headless in the project, and writes the final report to `.factory/delegate/<feature>-<ticket>-<n>.md`.

| Exit code | Meaning | Next step |
|---|---|---|
| 0 | report written | read it, then `factory advance` (tokens and duration go into the commit) |
| 75 | quota exhausted (reset time when the tool gives it) | wait, or rerun this pass with `factory delegate <feature> <ticket> --tool <other tool>` |
| 1 | error, or time limit exceeded | `factory advance`, which counts the pass as refused |

`--tool` and `--model` change one pass only, never the table; the journal records the substitution. `factory advance` stays the only judge, whatever the tool: it replays the same guards. A delegated pass has no stop hook, so `advance` is its only guard run.

**Read-only roles.** A Codex reviewer runs in the `read-only` sandbox: it cannot replay a mutation and says so in its review. **Antigravity has a hard limit here:** in `--mode plan`, agy refuses every shell command, even a read-only one. An agy reviewer cannot run the tests or `git diff`. Prefer Codex or Claude Code for the reviewer, security-reviewer and acceptance-tester roles.

**Hooks.** The factory's `pre-bash` filter (no commit, reset, push…) is wired into each tool when its CLI allows it. It is a prevention; the guarantee stays `advance`.

- Claude Code: passed with `--settings` on each pass.
- Codex: `factory install` writes the hook to `~/.codex/hooks.json` (or `$CODEX_HOME/hooks.json`), only when the file is missing; otherwise it prints the block to add. Codex asks to approve the hook once: run `codex` once and accept it, as `install` explains. Any change to the file asks for approval again. The factory never uses `--dangerously-bypass-hook-trust`.
- agy: `factory install` writes the hook to `~/.gemini/config/hooks.json` when it is missing. An agy hook that fails lets the command through.

**Remaining risks.**

- The tools run as the same system user: each one can read the credential files of the others on disk (`~/.codex/auth.json`, `~/.gemini/…`). Only environment variables are filtered. Studio removes this risk with one system user per tool.
- The prompt and the project's code go to the provider of each tool you choose. Codex can read `.env`; agy protects it.
- `~/.codex/config.toml` is outside the fingerprint that `advance` checks, because Codex writes it itself (approvals). A change to it during a pass goes unseen.
- It is not proven that Codex passes `FACTORY_DELEGATE` to its hook. If it does not, the Codex hook refuses nothing.
- The Claude Code relay (`--tool claude-code`) has not yet run a role that writes files: a manual smoke test is pending.

## Developing the factory

```bash
make check       # ruff, mypy --strict, import contracts, gitleaks, pytest
```

The factory is built with its own method: each ticket in `docs/features/agentic-factory/tickets/` has a `red` commit, then a `green` commit. Spec, architecture and the real-project trial live in `docs/features/agentic-factory/` (in French).

## License

MIT, see [LICENSE](LICENSE). Skills adapted from [mattpocock/skills](https://github.com/mattpocock/skills) keep their MIT license (`LICENSES/`).
