# Anthropic authoring practices: checklist

Distilled from Anthropic's "Skill authoring best practices", the Claude Code subagent docs, "Building effective agents" and "How we built our multi-agent research system". Check every item.

## Contents
- Frontmatter
- Body
- Progressive disclosure
- Workflows and feedback loops
- Scripts
- Subagents
- Evaluation

## Frontmatter

- [ ] `name`: lowercase letters, digits, hyphens; at most 64 chars; no `anthropic` or `claude`; matches the folder (skill) or file (agent) name.
- [ ] `description`: at most 1024 chars, no XML tags, **third person** ("Reviews diffs...", not "I review" or "You can").
- [ ] Description says **what** it does and **when** to use it, with the concrete trigger words users actually type. It is the only part always in context: it decides whether the skill fires.
- [ ] One trigger per distinct case; no synonym lists.

## Body

- [ ] **Concise.** Claude is already smart: include only what it would not know or do by default. Each paragraph must justify its tokens.
- [ ] **Degrees of freedom match fragility.** High freedom (prose guidance) when many approaches work; medium (template, pseudocode) when a preferred pattern exists; low (exact command or script) when operations are fragile or order matters.
- [ ] **A default, not a menu.** When several tools or approaches work, name one and give the escape hatch, rather than listing five.
- [ ] **Consistent terminology.** One term per concept throughout (and matching `GLOSSARY.md`).
- [ ] **Positive instructions.** State the target behaviour; use a prohibition only as a hard guardrail, paired with the positive.
- [ ] **No time-sensitive content** ("after August 2025 use..."). Put deprecated paths in a collapsed "Old patterns" section if needed.
- [ ] **Examples are concrete**: input/output pairs, not abstract descriptions.
- [ ] Body under **500 lines**.

## Progressive disclosure

- [ ] SKILL.md holds what every branch needs; material only some branches need moves to a sibling file behind a pointer that says **when** to read it.
- [ ] References are **one level deep** from SKILL.md (no file pointing to a file pointing to a file).
- [ ] Reference files over 100 lines start with a table of contents.
- [ ] Paths use forward slashes.

## Workflows and feedback loops

- [ ] Multi-step workflows are numbered, each step ending on a checkable **completion criterion** ("Done when: ...").
- [ ] Long workflows provide a checklist to copy and tick.
- [ ] Quality-critical steps have a **feedback loop**: run validator, fix, repeat until clean.
- [ ] Destructive or batch operations go plan → validate plan → execute.

## Scripts

- [ ] Say whether Claude should **run** the script or **read** it as reference.
- [ ] Scripts handle errors themselves and print actionable messages; no unexplained magic constants.
- [ ] Dependencies are listed; prefer the standard library.
- [ ] MCP tools are named fully qualified (`ServerName:tool_name`).

## Subagents

- [ ] **Single responsibility**: one job, one artifact, one report format.
- [ ] Description states when to delegate; add "Use proactively" only when the orchestrator should reach for it unprompted.
- [ ] **Least privilege** `tools`: read-only agents get no Write/Edit; omit `tools` only when the agent truly needs everything.
- [ ] `model` fits the job: `haiku` for fast lookups, `sonnet` for most work, `opus` for deep reasoning (architecture, hard review).
- [ ] The prompt defines: role, inputs (as context pointers), steps with completion criteria, boundaries (what it must not do), and the exact **report format**. The orchestrator only sees the report.
- [ ] It never assumes it can ask the user: unresolved decisions go in the report as open questions with recommended answers.
- [ ] Shared knowledge is preloaded via `skills:` rather than duplicated in each prompt.

## Evaluation

- [ ] At least **3 eval prompts** written before the body, covering the main branches.
- [ ] Baseline: run one eval without the skill to confirm the gap is real.
- [ ] Test in a **fresh session** (Claude B) after drafting with Claude A; observe where it strays, fix the document, not the prompt.
- [ ] Test with every model the skill or agent will run on.
