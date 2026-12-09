# 09: lecture seule, hooks et empreintes

Status: in-progress
Blocked by: 06
Spec stories: 8, 14
Security boundary: yes

## What to build
La prévention s'ajoute à la garantie d'`advance`. Les reviewers délégués tournent en lecture seule. Le filtre `pre-bash` de l'usine (git commit, reset, push…) se branche sur Codex et agy quand leur CLI le permet, dans le format de chaque outil. L'instantané d'un passage couvre aussi la table des rôles et `.git/info/exclude`, pour qu'un agent ne choisisse pas son reviewer et ne cache pas de fichier.

## Acceptance criteria
- [ ] 1. `factory-hook pre-bash <agent> --tool codex|agy` lit la commande dans l'entrée de l'outil et refuse les commandes git interdites dans la forme de l'outil ; sans `--tool`, le comportement Claude Code est inchangé. (spec critère 12)
- [ ] 2. Le hook d'agy laisse passer toute commande quand `FACTORY_DELEGATE` n'est pas posé, pour ne pas gêner les sessions agy de l'utilisateur hors de l'usine.
- [ ] 3. Un reviewer, security-reviewer ou testeur d'acceptation délégué à Codex tourne en `read-only` ; à agy, en `--mode plan`. (spec critère 6 ; menace C5)
- [ ] 4. Une table des rôles (usine ou projet) modifiée entre `factory next` et `factory advance` fait refuser le passage. (menace C2)
- [ ] 5. `.git/info/exclude` modifié pendant un passage fait refuser le passage. (menace C6)
- [ ] 6. Un ancien instantané sans empreinte de la table se charge et le contrôle est ignoré.

## Seams under test
`factory-hook pre-bash --tool` sur les entrées JSON enregistrées (`tests/fixtures/tools/agy/hook-input.json`) ; CLI de l'usine (`next`, `advance`) avec une table modifiée.

## Notes
Constats du ticket 00 : `--settings` d'agy refuse les hooks ; agy lit `~/.gemini/config/hooks.json` et `<projet>/.agents/hooks.json`, au format de Claude Code. Le branchement (fichier utilisateur posé par `factory install`) est au ticket 11. Codex : hook approuvé une fois par l'utilisateur, jamais `--dangerously-bypass-hook-trust`.

Revue 05-security-1, à appliquer ici :
- Nouvelle menace à noter dans le modèle : la configuration de projet des CLI (`.codex/config.toml`, `.agents/hooks.json`) qu'un passage qui écrit peut préparer pour un passage suivant moins confiné. L'empreinte de l'instantané inclut `.codex/` et `.agents/` ; évaluer `--ignore-rules` pour Codex.
- Enregistrer le format réel du hook `PreToolUse` de Codex (commande en texte ou en liste) par l'approbation unique prévue, puis compléter les fixtures.
- Review 16-1 : le hook classe « sans commande shell » d'après le nom de l'outil (`run_command` pour agy, matcher `Bash` pour Claude Code), pas d'après l'absence de la clé. Une entrée de l'outil shell sans commande texte est refusée (C18).
