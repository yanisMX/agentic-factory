---
name: brief
description: Turns a project contract (site, goal, success criterion, theme…) into everything the factory needs to start a site, through multiple-choice rounds instead of open grilling. Use when the user submits a contract or brief for a new project, or asks for a QCM to start one.
---

<!-- Adapted from mattpocock/skills (MIT), grilling: open rounds replaced by a contract and multiple-choice rounds. -->

# Brief

The user hands you a **contract**: what they already know about the project. Close every gap in it with **QCM** rounds: each open decision becomes a multiple-choice question whose options you derive from the contract, your recommendation first. The user clicks; the thinking that turns a goal into options is yours.

## Steps

### 1. Read the contract

Sort what the user gave into the fields of [CONTRACT.md](CONTRACT.md); free text is fine. **Objectif is the one field the user writes**, in their own words: when it is missing, ask for it in one plain message, then wait. Every other field is a QCM built from that goal. With no contract, every field is open: follow « Starting from nothing » in CONTRACT.md. First run `factory prefs`: the user's choices from past projects. A field a preference settles is **inferable**, and in a QCM the option matching a preference comes first, « (Recommandé) ». Give each field a status:

- **given**: in the contract;
- **inferable**: you can settle it from the contract, the codebase or the factory's defaults (CONTRACT.md names them). Settle it now and note the choice;
- **open**: only the user can decide.

Done when: every field of CONTRACT.md has a status, and every component it lists has a source field.

### 2. QCM rounds

Map the open fields as a design tree: the **frontier** is every open decision whose prerequisites are settled. Ask the whole frontier in one round with the AskUserQuestion tool:

- at most 4 questions per call, 2 to 4 mutually exclusive options each; your recommendation first, its label ending in « (Recommandé) »;
- options built from this contract (its goal, audience, theme), each description stating the consequence for the site;
- for a visual decision, a `preview` per option: a small ASCII layout, or the palette and type pairing in words;
- `multiSelect` only for lists that add up (pages, features);
- each question stands alone: it names the site and the item it settles.

Facts (stack, existing code, server, accounts) are yours to look up. An « Other » answer or a note reshapes the tree: recompute the frontier and ask the next round. Plan on 1 to 3 rounds. A fourth means the contract is too big for one feature: make the next round a QCM on which part to keep.

Done when: no field of CONTRACT.md is open.

### 3. Recap and one yes

Show the filled contract as one table: field, value, source (contract, QCM, default). Then one AskUserQuestion: validate, or name the field to change. A change goes back through step 2 for that field only.

After the yes, write each choice that differs from the factory default or from a preference: `factory pref "<choice>" --project ~/dev/<slug>`, with `--replaces <id>` when it changes a preference.

Done when: the user validates the recap and the new choices are written.

### 4. Hand over

A site is its own project, never a folder of the factory. In the **Dossier** of the recap (default `~/dev/<slug>`, which must be empty or absent):

1. Lay the site: `factory init --site <slug> --project ~/dev/<slug>`, then in that folder `git init`, `uv sync`, `npm install --prefix web`, `make check`, and commit the starting point.
2. Write the filled contract to `docs/features/<slug>/brief.md` there. Run the to-spec skill on it: the brief stands in for the interview, so to-spec synthesises without asking. Then the to-tickets skill: at most 3 tickets, left in `draft`. Commit `docs(<slug>): brief`.
3. Tell the user to reopen Claude Code in the site's folder and run `/factory-run <slug>`: the factory's hooks find the project from the session's folder, so the mockup step starts there.

Done when: the site's folder holds a green starting point, `brief.md`, `spec.md` (draft, with `Interface: web`, `Visibility:` and the 5-line `## Direction visuelle`) and the tickets (draft), all committed.

## Rules

- The success criterion becomes acceptance criteria checked from outside: a page, an action, a number. When the user's criterion has nothing to observe, the first round offers observable versions of it.
- `Profile: light` is the target. Accounts, payments, third-party secrets or more than 3 tickets put it out of reach: offer, as a QCM, a cut of scope or the full profile.
- Write questions, options and the recap in the user's language.
