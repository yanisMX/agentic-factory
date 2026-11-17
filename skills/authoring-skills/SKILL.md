---
name: authoring-skills
description: Create, review, or improve Claude Code skills (.claude/skills/*/SKILL.md) and subagents (.claude/agents/*.md) following Anthropic's authoring practices, with a validator. Use when writing a new skill or agent, editing one, or diagnosing one that triggers badly or behaves inconsistently.
---

# Authoring skills and agents

The writing craft (context pointers, information hierarchy, completion criteria, leading words, pruning) lives in the `writing-for-agents` skill: call it with the Skill tool before drafting. This skill adds the Anthropic rules and the workflow.

## Pick the container

| Need | Container |
|------|-----------|
| Talks with the user, or needs this conversation's context | **Skill**, run in the main session |
| Autonomous job with a clear input and output, benefits from a fresh context or parallelism | **Subagent** in `.claude/agents/` |
| Knowledge several agents need | **Model-invoked reference skill**, preloaded by agents via `skills:` |
| Workflow only a human starts | **User-invoked skill** (`disable-model-invocation: true`) |

A subagent cannot talk to the user and cannot dispatch subagents. A user-invoked skill cannot be called by any other skill.

## Workflow

Copy this checklist and tick it as you go:

```
- [ ] 1. Gap: one sentence on what Claude gets wrong or lacks today without this
- [ ] 2. Evals: 3 concrete prompts that should exercise it, each with the expected behaviour
- [ ] 3. Container chosen (table above)
- [ ] 4. Drafted from templates/ (SKILL.template.md or AGENT.template.md)
- [ ] 5. Checked against ANTHROPIC-BEST-PRACTICES.md, every item
- [ ] 6. Validator passes
- [ ] 7. Registered in CLAUDE.md's catalog
```

1. **Gap first.** If Claude already does it well by default, the skill is a no-op: stop.
2. **Evals before prose.** Write the three prompts into the skill folder as `EVALS.md` (or the agent's report). They are how the user tests it with a fresh session.
4. Templates: [templates/SKILL.template.md](templates/SKILL.template.md), [templates/AGENT.template.md](templates/AGENT.template.md). Agent frontmatter reference: [SUBAGENT-FORMAT.md](SUBAGENT-FORMAT.md).
5. Rules: [ANTHROPIC-BEST-PRACTICES.md](ANTHROPIC-BEST-PRACTICES.md).
6. Run, fix every error, rerun until it exits 0:

   ```bash
   python3 .claude/skills/authoring-skills/scripts/validate.py
   ```

7. Add one line to the catalog section of `CLAUDE.md` (name, container, one-line purpose).

Done when: all seven boxes are ticked and the validator exits 0.
