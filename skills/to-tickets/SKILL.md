---
name: to-tickets
description: Break an approved spec into tracer-bullet tickets with blocking edges, one file per ticket under docs/features/<slug>/tickets/. Use when planning implementation of a spec, or when the user asks for tickets, tasks, a breakdown, or a task graph.
---

<!-- Adapted from mattpocock/skills (MIT), engineering/to-tickets. Tracker replaced by local files. -->

# To Tickets

Break the spec into **tickets**: tracer-bullet vertical slices, each declaring the tickets that **block** it. Ticket format and statuses: [ARTIFACTS.md](../pipeline/ARTIFACTS.md).

## Process

### 1. Gather context

Read `spec.md`, `architecture.md` if it exists, `GLOSSARY.md` and the ADRs. Explore the codebase where the work will land. Ticket titles use the glossary vocabulary.

Look for **prefactoring**: "make the change easy, then make the easy change". Prefactor tickets come first.

### 2. Draft vertical slices

<vertical-slice-rules>

- Each slice cuts a narrow but COMPLETE path through every layer (schema, API, UI, tests): vertical, not one layer
- A completed slice is demoable or verifiable on its own
- Each slice fits in a single fresh context window
- Prefactoring comes first
- Each spec user story is covered by at least one ticket

</vertical-slice-rules>

Give each ticket its **blocking edges**: the tickets that must be done before it can start. Keep edges to what genuinely gates the work: every unnecessary edge removes parallelism.

**Wide refactors are the exception.** A mechanical change whose blast radius fans across the codebase (rename a column, retype a shared symbol) is sequenced as **expand–contract**: expand (add the new form beside the old), migrate call sites in batches each blocked by the expand, then contract (delete the old form) blocked by every batch.

For each technical risk in the PoC brief, consider a **spike** ticket first: time-boxed, its deliverable is an answer written into `architecture.md`, not production code.

### 3. Write the files

One file per ticket at `tickets/NN-<slug>.md`, numbered from `01` in dependency order (blockers first), `Status: draft`. Never one combined file. No file paths or code snippets in tickets, except a prototype snippet that encodes a decision.

### 4. Quiz the user

Present the breakdown as a numbered list: **title**, **blocked by**, **what it delivers**. Ask:

- Does the granularity feel right (too coarse, too fine)?
- Is each blocking edge real?
- Should any ticket be merged or split?

Iterate until the user approves, then set every ticket to `Status: ready`.

If you are running as a subagent and cannot reach the user, stop after step 3: return the numbered breakdown and these three questions in your report so the orchestrator runs the quiz.
