# 05: adaptateurs codex, agy et claude

Status: in-progress
Blocked by: 02, 13
Spec stories: 5, 8, 9, 10, 12, 14
Security boundary: yes

## What to build
Un adaptateur pur par CLI traduit un passage (rôle, réglage, prompt, reprise, lecture seule) en ligne de commande, entrée standard et environnement, puis lit le flux de la CLI en événements et en issue du passage : rapport, identifiant de conversation, jetons, quota, erreur. Ils lisent aussi l'entrée d'un hook et forment son refus. Ils reposent sur les vraies sorties enregistrées au ticket 00 (`tests/fixtures/tools/`). Studio réutilisera ces adaptateurs pour son chat.

## Acceptance criteria
- [ ] 1. Codex : `codex exec --json -C <projet> -o <fichier> -` avec `-c approval_policy="never"` ; sandbox `workspace-write` pour un rôle qui écrit, `read-only` pour un rôle en lecture seule ; reprise par `codex exec resume <id>` avec la sandbox passée par `-c sandbox_mode=...` ; prompt sur l'entrée standard. (spec critères 5, 6)
- [ ] 2. agy : `agy --input-format stream-json --output-format stream-json -p ""`, prompt envoyé en une ligne `{"event":"user","message":{"role":"user","content":...}}` sur l'entrée standard ; reprise par `--conversation <id>` ; jamais `--print-timeout`. (spec critères 5, 6)
- [ ] 3. Claude Code (relais) : `claude -p --output-format stream-json --verbose --agent factory-<rôle>`, prompt sur l'entrée standard, reprise par `--resume <id>`.
- [ ] 4. Pour chaque outil et chaque rôle, l'argv ne contient jamais `--dangerously-bypass-approvals-and-sandbox`, `danger-full-access`, `--dangerously-skip-permissions`, `--dangerously-bypass-hook-trust` ni `--trust`. (menace C4)
- [ ] 5. L'environnement retire `SSH_AUTH_SOCK`, `GH_TOKEN`, `GITHUB_TOKEN`, `FACTORY_DELEGATE_SOCKET` et toute variable `*_API_KEY`, `*_TOKEN`, `*_SECRET*` sauf la clé de l'outil lancé ; il pose `FACTORY_TOOL`, `FACTORY_MODEL` et `FACTORY_DELEGATE=1`. (menaces C7, C8 ; spec critère 5)
- [ ] 6. Sur les fixtures de succès et de reprise, l'issue donne le rapport final, l'identifiant de conversation et le total de jetons ; un usage absent donne « inconnu », jamais 0. (spec critères 5, 8)
- [ ] 7. Sur les fixtures de quota, l'issue est `quota` ; pour agy, l'heure de remise à zéro se lit dans la sortie de `agy usage --json`. (spec critère 9)
- [ ] 8. Un identifiant de conversation qui n'a pas la forme attendue par l'outil (UUID pour Codex et Claude Code, forme constatée pour agy) est rejeté. (menace C3)
- [ ] 9. Lecture de l'entrée d'un hook : la commande shell visée se lit dans l'entrée JSON de chaque outil (agy : `toolCall.args.CommandLine`) ; le refus a la forme de l'outil (Claude Code : code 2 ; agy : code 0 et `{"decision":"deny"}`) ; une entrée illisible donne un refus. (spec critère 12 ; menace C18)

## Seams under test
`factory.tools` : `invocation`, `events`, `outcome`, `hook_command`, `hook_reply`, sur les fixtures enregistrées.

## Notes
Constats du ticket 00 : `tests/fixtures/tools/README.md`. agy en `--mode plan` refuse toute commande shell : pour un rôle en lecture seule tenu par agy, utiliser `--mode plan` et l'écrire dans la documentation (ticket 12) ; la garantie « arbre inchangé » reste `advance`. Codex : `--add-dir` n'ouvre pas l'écriture sous `read-only` ; le prompt du reviewer dit de noter « mutation non rejouée : sandbox ».
