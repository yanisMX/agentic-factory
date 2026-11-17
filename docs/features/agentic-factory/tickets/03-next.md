# 03: `factory next` : l'étape suivante d'une fonctionnalité

Status: ready
Blocked by: 01
Spec stories: 56, 60
Security boundary: no

## What to build
Sur une fonctionnalité qui a des tickets, `factory next <feature>` lit les tickets et `state.json` (créé s'il n'existe pas, tous les tickets prêts à `ready`), applique la machine à états et affiche l'agent à lancer, le ticket, la phase et le brief (chemins à lire, commande suivante). Il écrit le fichier `current` lu plus tard par le hook. C'est la première tranche verticale : machine à états pure, état, lecture des tickets, CLI.

## Acceptance criteria
- [ ] `factory next` sur une fonctionnalité neuve désigne `factory-test-writer` sur le premier ticket `ready` dont tous les bloquants sont `done`
- [ ] La sortie liste uniquement des chemins (spec, architecture, ticket, reviews, commit rouge le cas échéant) et la commande suivante
- [ ] Toutes les transitions de la machine à états de l'architecture sont couvertes par des tests, y compris les passages à `blocked`
- [ ] Un ticket bloqué par un ticket non `done` n'est jamais proposé
- [ ] Sans ticket disponible, `next` indique pourquoi (tout est `done`, ou tout est bloqué)
- [ ] Le fichier `current` désigne la fonctionnalité, le ticket et l'agent proposés

## Seams under test
`machine.transition`, `next_step.next_step`, et la CLI `factory next`.

## Notes

