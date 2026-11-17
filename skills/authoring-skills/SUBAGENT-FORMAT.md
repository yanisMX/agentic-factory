# Subagent file format

A subagent is one Markdown file in `.claude/agents/<name>.md` (project) or `~/.claude/agents/` (user). Frontmatter configures it; the body is its **system prompt**. It starts with a fresh context window: it sees its system prompt, the brief the orchestrator sends, and `CLAUDE.md`, never the parent conversation.

## Frontmatter fields used in this repo

| Field | Required | Notes |
|-------|----------|-------|
| `name` | yes | lowercase-hyphen, equals the file name |
| `description` | yes | when the orchestrator should delegate; drives automatic delegation |
| `tools` | no | comma-separated allowlist (`Read, Grep, Glob, Bash`). Omitted = inherits every tool, MCP included |
| `model` | no | `haiku`, `sonnet`, `opus`, or `inherit` (default) |
| `skills` | no | YAML list of skills preloaded into the agent's context at start |
| `color` | no | display colour in the UI |

Other fields exist (permission mode, hooks, MCP servers, memory); check the current Claude Code subagent docs before using one, the format evolves.

## Tool sets used here

- **Read-only**: `Read, Grep, Glob` (+ `Bash` when it must run git, tests or linters; + `WebFetch, WebSearch` for research)
- **Writer of docs**: read-only + `Write, Edit`
- **Writer of code**: read-only + `Write, Edit, Bash`

## Constraints to design around

- No dialogue with the user: return open questions in the report.
- Nested dispatch is possible: a subagent can start other subagents (up to 3 levels by default). To keep orchestration in the main session, remove the tool with `disallowedTools: Agent`.
- `omitClaudeMd: true` hides `CLAUDE.md` from the agent.
- Background agents cannot get permission prompts answered: give them only tools the project's permission settings already allow.
