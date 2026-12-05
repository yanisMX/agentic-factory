# Agentic Factory

*[Français](README.fr.md)*

A local, test-driven software factory for [Claude Code](https://claude.com/claude-code). Each ticket goes through a TDD cycle run by specialised agents: failing tests, code, review. **The machine decides, the LLM executes**: transitions, verdicts and commits come from tested Python code, never from an agent's good will.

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

## Developing the factory

```bash
make check       # ruff, mypy --strict, import contracts, gitleaks, pytest
```

The factory is built with its own method: each ticket in `docs/features/agentic-factory/tickets/` has a `red` commit, then a `green` commit. Spec, architecture and the real-project trial live in `docs/features/agentic-factory/` (in French).

## License

MIT, see [LICENSE](LICENSE). Skills adapted from [mattpocock/skills](https://github.com/mattpocock/skills) keep their MIT license (`LICENSES/`).
