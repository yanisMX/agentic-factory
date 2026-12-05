# Contrat de projet

The template the user fills (any order, any field may be missing), then what each field feeds in the factory. Step 1 of the brief skill reads this file.

## Template

```
Site : <nom court, en minuscules : il devient le sous-domaine>
Objectif : <ce que le site permet, en une phrase>
Public : <qui le visite, sur quel appareil>
Critère de réussite : <ce qu'on observe quand c'est réussi>
Thème : <ambiance, références, couleurs>
Contenu : <pages ou fonctions attendues>
Données : <ce que le site garde : rien, formulaire, liste, comptes>
Visibilité : public | private
Dossier : <où naît le projet ; par défaut ~/dev/<site>>
Contraintes : <langue, accessibilité, délai>
Hors périmètre : <ce que le site ne fait pas>
```

## What each field feeds

| Field | Feeds | Default when inferable | Typical QCM when open |
|---|---|---|---|
| Site | slug, `factory init --site`, subdomain | the goal in one kebab-case word | 3 short names drawn from the goal |
| Objectif | spec: Problem Statement, Solution | — | never a QCM: the user writes it; a vague goal gets a QCM on its readings, narrowest first |
| Public | User Stories (actors), mobile or desktop first | mobile first | audience A / B / both |
| Critère de réussite | Acceptance Criteria, `factory stats` follow-up | — | 3 observable versions of the criterion |
| Thème | `## Direction visuelle` (product, character, world, signature moment, signature), frontend-design skill | — | 3 directions, each with a `preview`: palette, type pairing, one layout sketch |
| Contenu | User Stories, `web/pages.txt`, ticket cut | one page | pages or features as a `multiSelect` |
| Données | data model (SQLite), Profile | nothing stored | none / simple form / list managed by the owner |
| Visibilité | `Visibility:` in the spec, `factory publish` | private | public after a gitleaks scan / private |
| Dossier | `factory init --site --project`, the session to reopen | `~/dev/<site>` | asked only if the default exists already |
| Contraintes | Implementation Decisions, Further Notes | French, WCAG AA | only when one constraint changes the plan |
| Hors périmètre | Out of Scope | everything not in Contenu | the 2 or 3 tempting extras, kept out by default |

Components the factory needs before the mockup, each with a source above: slug, `Profile: light`, `Interface: web`, `Visibility:`, Problem Statement, User Stories, Acceptance Criteria, `## Direction visuelle` (5 lines), `web/pages.txt`, data model, Out of Scope, at most 3 tickets.

## Starting from nothing

`/brief` with no contract: one plain question, then three QCM rounds, each built from the answers before it.

0. **Objectif**: the user writes it in their own words, in one message. It is never a QCM: every option below comes from it.
1. **Public** (audience and device), **Données** (none / form / list managed by the owner), **Visibilité**, and **Critère de réussite** (3 observable versions of this goal).
2. **Site** (3 names drawn from the goal), **Thème** (3 directions with a `preview`), **Contenu** (`multiSelect` of pages for this goal).
3. **Contraintes** and **Hors périmètre**, only when an answer so far makes one decision open; otherwise their defaults go to the recap.
