# 06: factory delegate, lancement borné et rapport

Status: in-progress
Blocked by: 03, 04, 05, 14, 16
Spec stories: 5, 9, 11, 13, 15, 16
Security boundary: yes

## What to build
L'orchestrateur lance un rôle tenu par Codex ou agy par une seule commande. `factory delegate <feature> <ticket>` relit l'étape, construit le prompt du rôle depuis `agents/<rôle>.md` et le brief, lance la CLI dans le dossier du projet par un lancement borné (groupe de processus tué à l'échéance), puis écrit le rapport final dans `.factory/delegate/`, note le passage au journal et au verrou, et sort avec un code clair. `--tool` et `--model` substituent l'outil pour ce seul passage.

## Acceptance criteria
- [ ] 1. Le prompt contient le corps de `agents/<rôle>.md` sans son en-tête ni les blocs marqués propres à Claude Code, la consigne de lire les skills du rôle, le brief de `factory next` et le commit rouge s'il existe. (spec critère 5)
- [ ] 2. Succès : le rapport final est écrit dans `.factory/delegate/<feature>-<ticket>-<n>.md`, sans caractères de contrôle ni séquences ANSI ; la commande affiche son chemin et sort avec 0. (spec critère 5 ; menace C10)
- [ ] 3. Un fichier de rapport écrit par l'agent lui-même pendant le passage est remplacé par le rapport lu dans la sortie de la CLI. (menace C11)
- [ ] 4. Le journal reçoit une ligne au lancement et une à la fin, avec l'outil et le modèle du passage, sans aucun texte du modèle ; le verrou affiche le passage en cours et reste actif jusqu'à sa durée maximale. (spec critère 5, US 11)
- [ ] 5. `--tool <outil> [--model M]` lance ce seul passage avec cet outil ; la table des rôles ne change pas ; le journal note « substitution : <outil de la table> → <outil> ». (spec critère 10)
- [ ] 6. Au-delà de la durée maximale du rôle, la CLI et ses processus enfants sont tués ; la commande sort avec 1. Sur SIGTERM, elle tue aussi sa CLI avant de sortir. (spec critère 11 ; menace C13)
- [ ] 7. Quota épuisé : la commande sort avec 75, affiche la raison et l'heure de remise à zéro si connue, et n'écrit aucun rapport. (spec critère 9)
- [ ] 8. Refus avec code 1 et message : `.factory/` non ignoré par Git ; pas d'instantané pour ce ticket ou HEAD différent (« lancer factory next ») ; ticket qui n'est pas l'étape en cours ; rôle tenu par claude-code sans `--tool` (« lancer l'outil Agent ») ; CLI absente.

## Seams under test
CLI de l'usine (`factory next` puis `factory delegate`) avec de faux exécutables `codex` et `agy` en tête du `PATH`, qui rejouent les fixtures et notent argv, entrée standard et environnement. `runner.run_bounded` avec un faux exécutable qui dort et lance un petit-fils.

## Notes
Architecture : `prompt.py`, `runner.run_bounded`, `launch.LocalLauncher`, `delegate.py`, champ `delegation` du verrou. Durée des tests : `FACTORY_DELEGATE_TIMEOUT_SCALE` lu seulement sous `FACTORY_TESTING`.

Reviews 05-1 et 05-security-1, à appliquer ici :
- `LocalLauncher` lit le flux de la CLI en direct (`on_line`) et ne relit jamais le journal brut de `.factory/`, que l'agent délégué peut écrire : sinon une fausse ligne de quota donne un refus non compté et des relances sans fin.
- La commande du hook passée aux CLI cite `hook_command` avec `shlex.quote`, avec un test sur un chemin qui contient une espace.
- Le test de fumée vérifie qu'un Claude Code relais (`claude -p --agent factory-developer`) peut écrire ; sinon, ajouter `--permission-mode acceptEdits` aux rôles qui écrivent.
- Les jetons d'une reprise Codex sont cumulés sur le fil : soustraire le dernier total enregistré (ici ou au ticket 07).
