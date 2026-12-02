---
name: to-spec
description: Synthesise the current conversation into a feature spec at docs/features/<slug>/spec.md, without interviewing. Use at the end of PoC definition, or when the user asks to write up, formalise, or turn a discussion into a spec or PRD.
---

<!-- Adapted from mattpocock/skills (MIT), engineering/to-spec. Tracker replaced by local files. -->

Synthesise the current conversation, the PoC brief and your codebase understanding into a spec. Do NOT interview the user; only synthesise what you already know. Artifact rules: [ARTIFACTS.md](../pipeline/ARTIFACTS.md).

## Process

1. Explore the repo if you have not already (dispatch an `Explore` subagent for anything beyond a few files). Use the vocabulary of `GLOSSARY.md` throughout, and respect any ADRs in the area you touch.

2. Sketch the **seams** at which the feature will be tested. Prefer existing seams to new ones, and the highest seam possible: the fewer seams, the better, ideally one. Check with the user that these seams match their expectations.

3. Write `docs/features/<slug>/spec.md` from the template below with `Status: draft`.

<spec-template>

# Spec: <name>

Status: draft
Profile: full

## Problem Statement

The problem the user faces, from the user's perspective.

## Solution

The solution, from the user's perspective.

## User Stories

A LONG, numbered list. Each in the form:

1. As an <actor>, I want a <feature>, so that <benefit>

Extensive: cover every aspect of the feature. Ticket files reference these numbers.

## Acceptance Criteria

Numbered, observable from outside the code, each traceable to one or more user stories. The `factory-acceptance-tester` agent checks exactly this list.

## Implementation Decisions

Decisions made so far: modules to build or modify, their interfaces, architectural choices, schema changes, API contracts, specific interactions.

No file paths or code snippets: they go stale fast. Exception: a prototype snippet that encodes a decision more precisely than prose (state machine, schema, type shape), trimmed to the decision-rich parts and marked as from a prototype.

## Testing Decisions

- What makes a good test here: external behaviour only, never implementation details
- The agreed seams and the modules tested through them
- Prior art: similar tests in the codebase

## Out of Scope

## Further Notes

</spec-template>

For a small feature (at most 5 tickets, no user interface, no authentication, secrets or deploy chain), write `Profile: light` instead of `Profile: full`, keep the user stories short, and add a `## Plan` section after `## Implementation Decisions`: the modules and files to create or change, one line each. In the light profile there is no `architecture.md`: this plan replaces it.
