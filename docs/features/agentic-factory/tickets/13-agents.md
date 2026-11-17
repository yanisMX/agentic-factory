# 13: Les sept agents `factory-*`

Status: ready
Blocked by: 02, 10, 12
Spec stories: 15, 16, 17, 22, 23, 24, 31, 34, 35, 36, 38, 40, 41, 48, 49
Security boundary: yes

## What to build
Les sept définitions d'agents selon la section 2.6 de l'architecture : outils retirés, modèle, `maxTurns`, skills préchargés, hooks `stop` et `pre-bash`, `omitClaudeMd: true`, pas de `memory`, phrase de garde dans la description. Leurs consignes : lectures de démarrage, workflow de la phase, critère de fin, rapport au format du contrat, interdiction de commiter.

## Acceptance criteria
- [ ] Les 7 définitions passent le validateur d'`authoring-skills`
- [ ] Chaque définition retire l'outil `Agent` ; les trois agents en lecture seule n'ont ni `Write` ni `Edit`
- [ ] Chaque description commence par la phrase de garde
- [ ] Aucune définition ne contient de règle propre à un projet
- [ ] Les consignes du software engineer imposent le test de régression d'abord pour un bug, et la mise à jour de la section « Changements d'architecture »
- [ ] Les consignes du testeur d'acceptation couvrent la liste de non-régression ; celles de l'intégrateur couvrent la CI verte, le report dans l'architecture de projet et le smoke test
- [ ] Chaque agent rend le rapport du contrat

## Seams under test
Le validateur d'`authoring-skills` ; le comportement réel est vérifié au ticket 16.

## Notes

