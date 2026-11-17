# 12: Contrat, standards de l'usine et skill de sécurité

Status: ready
Blocked by: 01
Spec stories: 12, 13, 22, 25, 45, 50, 51, 59
Security boundary: no

## What to build
Le dépôt reçoit les skills existants (avec leurs licences), le contrat `ARTIFACTS.md` mis à jour (agents `factory-*`, reviews à deux sections et nommage, `state.json`, marqueur de sécurité, phase 3 par la session principale, phase 7, commits par `advance`), les standards initiaux de l'usine (règles issues des décisions de conception, format avec source), et le nouveau skill `security-threat-model` (grille de sévérité).

## Acceptance criteria
- [ ] Le contrat décrit les 7 phases, les 7 agents `factory-*`, le format des tickets avec `Security boundary:`, le format de review avec catégories et sévérités, et `state.json`
- [ ] Les standards de l'usine font moins de 100 lignes et chaque règle a son pourquoi, son application et sa source
- [ ] Les standards contiennent au moins : un bug = un test de régression d'abord ; ne jamais affaiblir un test ; pas de seuil de couverture
- [ ] Le skill `security-threat-model` définit ce qui est bloquant et ce qui ne l'est pas
- [ ] Les skills existants sont dans le dépôt, licences comprises
- [ ] Le validateur d'`authoring-skills` accepte chaque skill

## Seams under test
Le validateur d'`authoring-skills`.

## Notes
Les skills existants sont copiés dans le dépôt ; ils ne seront remplacés par des liens dans `~/.claude` qu'à l'installation réelle (ticket 11).
