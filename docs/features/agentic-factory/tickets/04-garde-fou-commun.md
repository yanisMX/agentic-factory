# 04: Garde-fou commun et agents en lecture seule

Status: ready
Blocked by: 03
Spec stories: 36, 58, 61
Security boundary: yes

## What to build
`factory guard <agent> <feature> <ticket>` rend un verdict sans effet. Ce ticket pose les règles communes à tous les agents (instantané Git inchangé : `HEAD`, branche, pile de stash ; `state.json` et statuts non modifiés ; dépôt de l'usine propre et à son commit enregistré ; hooks et configuration Git du projet inchangés) et la règle des agents en lecture seule (arbre de travail inchangé).

## Acceptance criteria
- [ ] Un commit, un `reset`, un changement de branche ou un `stash` fait pendant le passage → verdict négatif avec la raison
- [ ] Une modification de `state.json` ou d'une ligne `Status:` par l'agent → verdict négatif
- [ ] Une modification non commitée ou un commit inattendu dans le dépôt de l'usine → verdict négatif, quel que soit le reste
- [ ] Une modification de `.git/hooks` ou de la configuration Git locale → verdict négatif
- [ ] Pour `factory-reviewer`, `factory-security-reviewer` et `factory-acceptance-tester`, tout fichier modifié ou ajouté → verdict négatif
- [ ] Un passage honnête d'un agent en lecture seule → verdict positif
- [ ] Seul `gitops` lance `git`

## Seams under test
`guards.check` et la CLI `factory guard`, sur de vrais dépôts Git temporaires.

## Notes

