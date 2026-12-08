# 04: factory next affiche l'outil du rôle

Status: in-progress
Blocked by: 03
Spec stories: 4
Security boundary: no

## What to build
L'orchestrateur ne choisit jamais l'outil. Quand le rôle de l'étape est tenu par un autre outil que claude-code, `factory next` l'affiche avec la commande à lancer. La lecture de l'étape est séparée de son enregistrement (instantané, journal) pour que `factory delegate` puisse la relire sans effet.

## Acceptance criteria
- [ ] 1. Rôle tenu par claude-code : la sortie de `factory next` est identique à aujourd'hui. (spec critère 3)
- [ ] 2. Rôle tenu par codex ou agy : `factory next` affiche une ligne `Outil: <outil>/<modèle>` (`défaut` si aucun modèle) et `→ Lancer : factory delegate <feature> <ticket>` à la place du nom de l'agent à lancer. (spec critère 4)
- [ ] 3. La lecture de l'étape seule (`plan_step`) n'écrit ni instantané, ni journal, ni `current.json` : deux appels donnent la même étape et ne changent aucun fichier.

## Seams under test
CLI de l'usine (`factory next`) sur un dépôt temporaire avec une table des rôles.

## Notes
Architecture : `next_step.py` (`plan_step` / `next_step`).
