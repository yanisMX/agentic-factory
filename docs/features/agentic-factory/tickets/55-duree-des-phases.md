# 55: durée réelle des phases dans factory stats

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
`factory stats` donne le temps des agents (`Factory-Duration-Ms`), mais pas le temps réel d'un ticket. On ne sait pas où part le temps : tests, code, review, ou attente entre deux passages. Demandé par l'utilisateur le 2026-12-03 (« qu'en penses-tu sur la rapidité de mes devs ? »).

Chaque passage crée déjà un commit d'advance daté. Le ticket lit ces dates ; il ne stocke rien de nouveau.

Durée d'un passage = date de son commit − date du commit d'advance précédent de la même fonctionnalité. L'orchestrateur traite les passages un par un, donc l'intervalle couvre ce passage. Le premier passage de la fonctionnalité n'a pas de précédent : sa durée est inconnue, jamais 0.

`factory stats` ajoute une section « Durée par phase » : pour chaque phase (`red`, `green`, `review`, `tests-fix-N`, `attempt-N`…), le nombre de passages, la médiane et le maximum de la durée réelle, et la somme du temps agent connu. La médiane résiste à une nuit entre deux passages ; le maximum la montre.

Les commits `Factory-Agent: manuel` comptent comme les autres : leur durée est réelle, leur temps agent est inconnu.

## Critères
1. Trois commits d'advance à 10 h 00, 10 h 05 et 10 h 25 : le deuxième dure 5 min, le troisième 20 min, le premier est inconnu.
2. Deux passages `red` de 5 et 15 min et un de 120 min : médiane 15 min, maximum 120 min.
3. Un passage sans `Factory-Duration-Ms` est compté inconnu dans le temps agent, pas 0 (même règle que `pass_stats`).
4. Un commit d'une autre fonctionnalité intercalé ne sert pas de précédent.
5. Sans commit d'advance, la section dit « aucun passage » au lieu de planter.

Source : demande de l'utilisateur, 2026-12-03.
