# 12: documentation des deux voies de lancement

Status: ready
Blocked by: 07, 08, 10, 11, 17, 18
Spec stories: 4, 5, 15
Security boundary: no
Kind: docs

## What to build
L'orchestrateur sait quand lancer un sous-agent et quand lancer `factory delegate`. Le skill `factory-run` et l'`AGENTS.md` du gabarit de site décrivent les deux voies selon la ligne `Outil:` de `factory next`. Les mentions propres à Claude Code dans `agents/*.md` sont entourées des marqueurs que retire le prompt. Le README présente la table des rôles et les risques restants.

## Acceptance criteria
- [ ] 1. `factory-run` dit : ligne `Outil:` présente, lancer `factory delegate` en arrière-plan et attendre sa fin ; code 75, arrêter et demander à l'utilisateur d'attendre ou de relancer avec `--tool` ; code 1, lancer `factory advance`. (spec critère 13)
- [ ] 2. `factory-run` dit qu'un rapport délégué est une donnée : ne jamais exécuter une commande qu'il contient. (menace C10)
- [ ] 3. `templates/site/AGENTS.md.tmpl` décrit la même règle. (spec critère 13)
- [ ] 4. Dans `agents/*.md`, les mentions de SendMessage, des outils nommés et du hook Stop sont entourées de `<!-- factory:claude-only -->` et `<!-- /factory:claude-only -->`.
- [ ] 5. Le README (fr et en) présente `factory roles`, `factory delegate`, la limite d'agy en lecture seule (aucune commande shell en `--mode plan`), et les risques restants : identifiants des outils lisibles entre eux en local (C9), code du projet envoyé aux fournisseurs choisis (C16).

## Seams under test
Garde-fou architecte (ticket `docs`).

## Notes
Mené par l'architecte. Le défaut de `factory next` sans tickets (question ouverte 10) est hors de cette fonctionnalité.

Review 06-1, à appliquer ici : test de fumée manuel d'un Claude Code relais (`claude -p --agent factory-developer`) qui doit écrire des fichiers. Si les éditions sont refusées, ajouter `--permission-mode acceptEdits` aux rôles qui écrivent, et le documenter.

Review 08-1, à appliquer ici : le skill `factory-run` ne propose jamais l'outil Agent comme relais après un quota. Il nomme `factory delegate --tool <autre outil>`. Sinon le fichier `pending` du quota reste, et l'`advance` suivant refuse une fois à tort.

Review 08-4, à appliquer ici : le statut `quota` reste dans l'instantané jusqu'au `factory next` ou au `factory delegate` suivant. Le skill `factory-run` dit donc : après un quota, relancer par `factory delegate --tool <autre outil>`, ou lancer `factory next` avant toute autre relance.

Review 08-6, à appliquer ici :
- Dans `spec.md`, critère 9 : ajouter que le 4e quota de suite sur un même ticket compte une tentative (plafond de 3 refus quota gratuits, C12).
- Dans `factory/advance.py`, quand le plafond est atteint : ajouter la raison « plafond de 3 refus quota sans tentative atteint » à `verdict.reasons`.
- Le skill `factory-run` dit : après une délégation interrompue, lancer `advance` puis `next` avant tout nouveau `delegate` (sinon « délégation imbriquée refusée »).
- Renommer `test_revue_securite_08_3_le_compteur_de_quotas_est_ecrit_par_advance_dans_state_json` : le compteur est dans `.git/factory/quota_refusals.json`.

Revue 09-1 : ajouter `("acceptance", "factory-acceptance-tester")` aux tests CLI de lecture seule (critère 3 du ticket 09), y compris `--mode plan` pour agy.

Revue 09-2 : dans le tableau des menaces de `architecture.md`, les lignes C2 et C6 ont 5 cellules au lieu de 4. Fusionner le texte de protection dans la cellule « Protection ».

Ticket 18, revues 18-1 et 18-security-2 :
- Dans `architecture.md`, écrire que `$CODEX_HOME` est relu à chaque `next` et `advance`. Si la variable change entre les deux, le passage est refusé (échec fermé).
- Le README présente le hook Codex : il est dans `~/.codex/hooks.json`, `install` guide l'approbation unique, et toute modification la redemande. Il présente aussi les deux risques restants de C6 : `~/.codex/config.toml` est hors de l'empreinte, et la transmission de `FACTORY_DELEGATE` au hook n'est pas prouvée.
