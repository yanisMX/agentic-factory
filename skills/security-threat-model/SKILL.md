---
name: security-threat-model
description: Severity rubric and threat-model method for the agentic factory. Use when writing the threat model of a feature architecture, reviewing a ticket or a feature diff for security, or deciding whether a security finding blocks.
---

# Security threat model

Decide what is worth protecting, where it can be attacked, and whether a finding blocks. A blocking security finding sends the ticket back; a minor one is recorded and counted.

## Threat model (architect, phase 2)

Write a short section in the feature `architecture.md`:

1. **Assets**: what must not leak or be altered (secrets, user data, history, money).
2. **Entry points**: every input the feature accepts (HTTP, CLI arguments, files, environment, model output, tool results).
3. **Trust boundaries**: where data crosses from less trusted to more trusted. Mark the tickets that cross one. `Security boundary: yes` only when the ticket changes (a) server code that receives untrusted input (route, MCP tool, file, model output), (b) authentication, sessions, permissions or isolation between users, or (c) secrets, production configuration, or the build, CI and deploy chain. A front-end, docs or style ticket whose server keeps the authority gets `Security boundary: no`: the reviewer's « Sécurité » section and the final security review cover it.
4. **Threats**: per entry point, what an attacker or a misbehaving agent could do (spoofing, tampering, disclosure, denial, privilege escalation).
5. **Mitigations**: the control for each threat, and the test that proves it.

## Blocking

A finding is `[blocking]` when it gives a realistic path to one of these:

- Injection: user or model input reaching a shell, SQL, path, template or `eval` without validation or parameters.
- Broken authentication or authorization: an action reachable without the required token, or identity taken from a request argument instead of the connection.
- Secret exposure: a secret in the repository, a log, an error message, a URL or a client response.
- Path traversal or arbitrary file write outside the intended directory.
- Unbounded cost or resource use reachable from outside (no limit on turns, budget, size or rate).
- A guard or check that can be skipped: a security control that is not on every path.
- A mitigation from the threat model that is missing or has no test.

## Non-blocking

Record as `[minor]`:

- Defense in depth on top of a control that already holds.
- Hardening without a realistic attack path in this deployment.
- Missing security headers, verbose but harmless errors, dependency pinning.
- Style or naming in security code.

## Writing findings

One line per finding, in the review file format of [ARTIFACTS.md](../pipeline/ARTIFACTS.md):

```
- [blocking] [injection] app/run.py:42: task title passed to the shell unquoted
```

Name the entry point, the asset at risk and the fix. Categories: `injection`, `auth`, `secrets`, `path`, `cost`, `bypass`, `missing-mitigation`, `hardening`.
