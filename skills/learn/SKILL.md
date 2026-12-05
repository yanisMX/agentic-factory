---
name: learn
description: Turns the lessons sites wrote to the factory's Obsidian vault into changes to the factory itself (skills, agents, guards, templates, standards). Use when the user asks to learn from past sites, to process the lessons, or to improve the factory from experience.
---

# Learn

Run in the factory's repository. Each open lesson in the vault is a **debt** of the factory: a site paid for a gap that the next site should not meet. Settle the debts in TDD, then tick them.

## Steps

### 1. Collect

Run `factory lessons`: one line per open lesson, `<id> <date> [<site>/<feature>] <finding> → <fix>`. When a finding needs context, read the site's note in `Projets/` of the vault (`factory vault path`) and the site's `docs/journal.md`.

Run `factory prefs` too: a preference met on 3 projects or more is a candidate default of the factory (the defaults column of the brief skill's CONTRACT.md); propose it as a group of its own.

Done when: every open lesson and every candidate preference is read.

### 2. Group

Group the lessons by the factory file they change: a skill, an agent, a guard or other code, a template, the standards. Merge lessons that say the same thing; a finding met on 2 sites or more weighs more. For each group, write one proposal: the file, the change, the lesson ids it settles. A lesson tied to one site's quirk gets the proposal « close without change », with its reason.

Done when: every open lesson sits in exactly one group.

### 3. One yes

Show the groups as one table: target file, change, lessons, weight. Then one AskUserQuestion (`multiSelect`): the groups to build. A group left unpicked keeps its lessons open.

Done when: the user has picked.

### 4. Build

On a branch `feature/lecons-<YYYY-MM-DD>`, build each picked group:

- code and guards: tdd skill, a red commit then a green one, `make check` green;
- skills and agents: writing-for-agents and authoring-skills skills, validator at 0 errors;
- standards: the format of the factory-run retrospective.

One commit per group; its message names the lessons it settles. « Close without change » lessons go in one last commit, `docs(lecons): sans suite`, which lists each with its reason.

Done when: every picked group has its commit and `make check` is green.

### 5. Tick

For each settled lesson: `factory lessons done <id> <commit>`. Then commit the vault: `git -C "$(factory vault path)" commit -am "leçons : <ids>"`. Show the user the push and pull request commands; push only after their yes.

Done when: `factory lessons` lists only the lessons of unpicked groups.
