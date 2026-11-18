# 29: un seul agent développeur, repris après le commit rouge, et passages mesurés

Status: ready
Blocked by: None
Security boundary: yes

## Ce que livre ce ticket
Décision prise avec l'élève le 2026-11-18, après lecture de l'article « Création d'agents : quand intégrer des sous-agents dans votre boucle d'agents principale » (claude.com, 2026-10-22). Les mesures du durcissement de kanban-agent donnent 23 passages d'agents pour 3 tickets, dont 13 pour le duo test writer → software engineer. L'article recommande de fusionner d'abord les agents appelés ensemble qui se passent leur travail, en ne changeant qu'une chose à la fois et en mesurant.

Ce ticket fusionne `factory-test-writer` et `factory-software-engineer` en un seul agent, `factory-developer`. Celui-ci écrit les tests rouges et s'arrête ; `advance` vérifie le rouge et fait le commit rouge, ce qui est le signal de départ. L'orchestrateur relance alors `factory next`, puis **reprend le même agent** (SendMessage) pour l'implémentation : l'agent garde le ticket, le code et ses tests en contexte, au lieu d'un résumé passé à un agent neuf. Les garde-fous ne changent pas : c'est Git, pas la séparation des agents, qui garantit le TDD.

Il ajoute aussi la mesure qui manque : les tokens et la durée de chaque passage sont écrits dans son commit, et `factory stats` les totalise. Le durcissement 2 de kanban-agent servira de première comparaison avec le durcissement 1.

## Critères d'acceptation
- [ ] `factory next` désigne `factory-developer` pour les phases `ready` (tests rouges), `tests-fix` et `code`
- [ ] Le garde-fou de `factory-developer` est choisi par la phase : en `ready`/`tests-fix`, celui de l'ancien test writer (tests rouges pour la bonne raison, squelettes seulement) ; en `code`, celui de l'ancien software engineer (aucun test du commit rouge modifié, configuration inchangée, changements d'architecture notés, `make check` vert). Tous les refus existants sont conservés, testés par l'entrée `advance`
- [ ] Le hook `stop` et le hook `pre-bash` de `factory-developer` appliquent le garde-fou de la phase courante
- [ ] `agents/factory-test-writer.md` et `agents/factory-software-engineer.md` sont supprimés ; `agents/factory-developer.md` décrit les deux temps (tests rouges puis arrêt ; implémentation à la reprise) et interdit de commencer l'implémentation avant le message de reprise
- [ ] Le skill `factory-run` dit : après un commit rouge accepté, lancer `factory next`, puis reprendre le même agent avec le brief imprimé et le commit rouge ; après une revue bloquante, lancer un agent **neuf** (règle de la spec Kanban : pas d'auto-confirmation)
- [ ] `factory advance` accepte `--tokens N` et `--duration-ms N` (entiers positifs, facultatifs) et les écrit en lignes de pied `Factory-Tokens` et `Factory-Duration-Ms` ; une valeur invalide est refusée sans commit
- [ ] `factory stats <feature>` affiche, par agent et au total : nombre de passages, passages refusés, tokens et durée cumulés (les commits sans ces lignes comptent comme inconnus, pas comme 0)
- [ ] `factory install --dry-run` montre l'ajout de `factory-developer` et le retrait des liens des deux anciens agents ; l'installation réelle reste un arrêt avec l'élève
- [ ] README, `ARCHITECTURE`/`ARTIFACTS.md` et la section 5 de l'architecture de l'usine sont à jour ; aucune mention restante des deux anciens agents hors historique (`essai/`, tickets passés)
- [ ] Un test de régression rejoue un ticket complet (rouge accepté, reprise, vert accepté) avec le seul `factory-developer` (règle F-001)

## Notes
- Point à vérifier en premier (petit spike) : un agent repris par SendMessage déclenche-t-il bien son hook `Stop` à la fin du second passage, et `maxTurns` est-il compté par reprise ou cumulé ? Si cumulé, monter `maxTurns` en conséquence (aujourd'hui 40 + 60).
- Les chiffres d'usage renvoyés par un agent repris sont peut-être cumulés depuis son lancement : `stats` doit le savoir pour ne pas compter deux fois (à trancher par le spike).
- Mesure de comparaison, à noter dans le rapport du durcissement 2 : passages, refus, cycles de revue, défauts bloquants (dont ceux de la sécurité finale), acceptation, interventions humaines. Un gain de passages ne compte que si la qualité est égale (loi de Goodhart).
- Hors périmètre : l'intégrateur fait par l'orchestrateur (candidat suivant, un changement à la fois), le parallélisme des tickets.
