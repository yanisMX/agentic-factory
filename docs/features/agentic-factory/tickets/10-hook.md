# 10: Adaptateur hook : modes `stop` et `pre-bash`

Status: ready
Blocked by: 02, 04
Spec stories: 39, 40, 58
Security boundary: yes

## What to build
`hook.py` traduit les hooks Claude Code vers le cœur. En mode `stop`, il lit le fichier `current`, lance le même `check` que `advance`, et renvoie le code 2 avec les raisons en cas d'échec. En mode `pre-bash`, il refuse les commandes Git interdites (`commit`, `reset`, `stash`, `checkout`/`switch` de branche, `rebase`, `merge`, `push`) avec une explication.

## Acceptance criteria
- [ ] Alimenté par un JSON identique à celui de Claude Code, le mode `stop` rend le même verdict que `factory guard` pour une même situation
- [ ] Échec → code 2 et raisons lisibles ; succès → code 0
- [ ] Le mode `pre-bash` refuse chaque commande Git interdite et accepte les autres (`git status`, `git diff`, `git log`)
- [ ] Sans fichier `current`, le mode `stop` refuse avec une raison explicite
- [ ] Le comportement respecte les constats du spike (ticket 02)

## Seams under test
`hook.py` alimenté par l'entrée standard.

## Notes
Le filtre `pre-bash` est contournable par construction ; il n'est qu'une prévention, la garantie reste le garde-fou.
