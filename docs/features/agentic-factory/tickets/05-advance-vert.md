# 05: `factory advance` : garde-fou du software engineer et commit vert

Status: ready
Blocked by: 04
Spec stories: 21, 29, 30, 60
Security boundary: yes

## What to build
`factory advance` devient le seul chemin de transition. Pour la phase `code`, il exécute le garde-fou du software engineer (`make check` entièrement vert, aucun fichier de test modifié depuis le commit rouge), crée le commit vert avec ses lignes de pied, met à jour `state.json` et le statut du ticket dans ce même commit. En cas d'échec, rien n'est commité et la raison est affichée.

## Acceptance criteria
- [ ] Phase `code`, `make check` vert, tests intacts → un commit `factory(NN): green` avec `Factory-Agent`, `Factory-Ticket`, `Factory-Phase`, et le ticket passe en `review`
- [ ] Un fichier de test modifié depuis le commit rouge → aucun commit du travail (seul `state.json` est commité pour compter la tentative), raison affichée
- [ ] `make check` rouge, y compris un test d'un ticket précédent cassé → aucun commit du travail (seul `state.json` est commité pour compter la tentative), raison affichée
- [ ] Les règles communes du ticket 04 s'appliquent aussi dans `advance`
- [ ] `state.json` et le statut du ticket sont modifiés dans le même commit que le travail
- [ ] Une ligne `Status:` modifiée à la main est détectée au passage suivant
- [ ] Le garde-fou rend le même verdict via `factory guard` et via `factory advance`

## Seams under test
`advance.advance` et la CLI `factory advance`.

## Notes

