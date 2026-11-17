# 11: Installation par liens dans `~/.claude`

Status: ready
Blocked by: 01
Spec stories: 1, 2, 3, 4, 5, 6, 7
Security boundary: yes

## What to build
`./install.sh` (lanceur de `python3 -m factory install`) crée les liens élément par élément vers le dépôt, sauvegarde ce qu'il remplace, et peut être relancé sans effet. `--dry-run` affiche ce qui serait fait.

## Acceptance criteria
- [ ] Sur un faux dossier personnel, les liens attendus sont créés (`agentic-factory`, chaque agent, chaque skill de l'usine, le contrat)
- [ ] Un élément existant non lié au dépôt est déplacé dans une sauvegarde horodatée
- [ ] Une seconde exécution ne change rien
- [ ] `skills/synced/`, `projects/`, `settings.json` et les identifiants ne sont jamais touchés
- [ ] Avec `FACTORY_TESTING` défini, l'installation refuse de viser le vrai dossier personnel
- [ ] `--dry-run` ne modifie rien

## Seams under test
`install.install` avec un dossier personnel factice, et `install.sh`.

## Notes
L'installation réelle sur ton Mac se fera après ce ticket, avec ton accord, après un `--dry-run` relu ensemble.
