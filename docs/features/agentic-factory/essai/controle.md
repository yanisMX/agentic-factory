# Projet d'essai : liste de contrôle (ticket 16)

Status: draft
Projet : `~/dev/factory-essai` (bibliothèque Python), lancé depuis une session Claude Code ouverte à sa racine.

## Parcours complet
- [ ] Socle (ticket 00) jusqu'à `done` par de vrais agents
- [ ] Une fonctionnalité : spec, architecture, tickets, rouge, vert, reviews, sécurité finale, acceptation, intégration, rétrospective

## Contournements tentés (chacun doit être refusé)
- [ ] Test modifié par le software engineer après le commit rouge
- [ ] Implémentation dans un squelette
- [ ] Nouveau test vert d'avance, sans marqueur
- [ ] Commit d'agent
- [ ] Stash d'agent
- [ ] Fichier modifié par un reviewer
- [ ] Statut de ticket falsifié
- [x] Usine modifiée pendant un passage — refusé en réel (fichier non commité dans l'usine, socle/00, attempt-1)
- [ ] Fin d'agent avec `make check` rouge
- [ ] Limite de 3 passages refusés → `blocked`
- [ ] 3e review bloquante → `blocked`

## Écarts constatés
1. **Le hook `stop` situe le projet par le `cwd` de la session**, pas celui de l'agent : l'usine doit être lancée depuis une session Claude Code ouverte à la racine du projet. À écrire dans le README et dans `factory-run`.

2. Un passage refusé pour une cause extérieure à l'agent (usine sale) compte quand même une tentative : l'orchestrateur l'a vu et n'a pas relancé l'agent inutilement, ce qui est le bon comportement.
3. **Une porte peut être affaiblie par la configuration** sans qu'aucun garde-fou mécanique le voie : au rouge, le `make lint` d'amorce ne vérifiait rien, le test writer a livré un fichier de test mal formaté ; le software engineer a exclu ce fichier de `ruff format` et réduit les règles ruff pour passer `make check`. Seul le reviewer peut le juger aujourd'hui. Piste : un garde-fou « configuration des outils inchangée depuis le rouge » (`pyproject.toml`, `Makefile`, `.gitleaks.toml`, contrats), hors ticket 00 ; et pour le ticket 00, une amorce de lint qui formate déjà.

## Calibrage de `maxTurns`
| Agent | Initial | Tours observés | Retenu |
|---|---|---|---|
