# Spec : un outil d'agent par rôle

Status: approved
Profile: full

## Problem Statement

Aujourd'hui, chaque rôle de l'usine est un sous-agent Claude Code, lancé par l'orchestrateur avec l'outil Agent et repris par SendMessage. J'ai aussi des abonnements Codex et Antigravity (`agy`). Je veux que Claude Code orchestre, qu'Antigravity écrive le code et que Codex fasse les reviews. Trois gains :
- **un second avis réel** : le reviewer n'est plus le même modèle que l'auteur ;
- **la charge répartie** sur trois abonnements au lieu d'un ;
- **le choix par rôle** du modèle le plus adapté.

## Solution

Une table des rôles dit quel outil, quel modèle et quel effort tiennent chaque rôle. `factory next` affiche l'outil du rôle. Pour un rôle tenu par Claude Code, rien ne change. Pour un rôle tenu par un autre outil, l'orchestrateur lance `factory delegate <feature> <ticket>` au lieu de l'outil Agent :
1. la commande lit l'étape de `factory next` ;
2. elle lance la CLI de l'outil en mode headless, avec le prompt du rôle et le brief ;
3. elle écrit le rapport final dans un fichier.

L'orchestrateur lit ce rapport comme celui d'un sous-agent, puis lance `factory advance`. Les garde-fous ne changent pas : `factory advance` les rejoue, quel que soit l'outil.

Réglage par défaut proposé : orchestrateur et architecte sur Claude Code, `factory-developer` sur Antigravity, `factory-reviewer` et `factory-security-reviewer` sur Codex, testeur d'acceptation et intégrateur sur Claude Code.

## User Stories

1. En tant qu'utilisateur, je veux assigner à chaque rôle de l'usine un outil (claude-code, codex, agy), un modèle et un effort, afin de choisir qui fait quoi.
2. En tant qu'utilisateur, je veux voir la table des rôles en vigueur, afin de savoir quel outil fera le prochain passage.
3. En tant qu'utilisateur, je veux une table par défaut au niveau de l'usine, et une surcharge par projet, afin de tester un réglage sur un seul site.
4. En tant qu'orchestrateur, je veux que `factory next` affiche l'outil, le modèle et la commande à lancer, afin de ne jamais choisir l'outil moi-même.
5. En tant qu'orchestrateur, je veux lancer un rôle tenu par Codex ou Antigravity par une seule commande, afin de garder la même boucle qu'avec un sous-agent.
6. En tant qu'orchestrateur, je veux reprendre le même développeur Antigravity après le commit rouge, afin qu'il garde le contexte du ticket, comme avec SendMessage.
7. En tant qu'orchestrateur, je veux un développeur neuf après une review bloquante, afin que la correction ne soit pas jugée par le raisonnement de son auteur.
8. En tant qu'utilisateur, je veux qu'un reviewer tenu par Codex tourne en lecture seule, afin qu'il ne puisse rien modifier, même par erreur.
9. En tant qu'orchestrateur, je veux le rapport final de l'outil dans un fichier, afin de le copier mot pour mot dans le fichier de review.
10. En tant qu'utilisateur, je veux que les jetons et la durée d'un passage délégué soient rattachés au passage, afin que `factory stats` compare les outils.
11. En tant qu'utilisateur, je veux que le journal et le verrou nomment l'outil et le modèle de chaque passage délégué, afin de savoir qui a fait quoi.
12. En tant qu'utilisateur, je veux qu'un quota épuisé arrête la délégation avec un code de sortie dédié et l'heure de remise à zéro si l'outil la donne, afin de décider : attendre, ou relancer le rôle avec un autre outil.
13. En tant qu'orchestrateur, je veux relancer un passage avec un autre outil pour une seule fois (`--tool`), sans changer la table, afin de contourner un quota.
14. En tant qu'utilisateur, je veux que les mêmes interdits Git (commit, reset, push…) soient bloqués chez Codex et Antigravity quand leur CLI permet un hook, afin de garder la prévention en plus de la garantie.
15. En tant qu'utilisateur, je veux que les consignes de chaque rôle restent dans un seul fichier, afin qu'un changement s'applique à tous les outils.
16. En tant qu'utilisateur, je veux qu'un passage délégué ait une durée maximale, afin qu'une CLI bloquée ne fige pas l'usine.

## Acceptance Criteria

1. `factory roles` affiche, pour chaque rôle, l'outil, le modèle, l'effort et la source (usine ou projet). (US 2)
2. `factory roles set <rôle> <outil> [--model M] [--effort E] [--project P]` écrit le réglage dans `config.toml` de l'usine, ou du projet avec `--project`. Un rôle ou un outil inconnu est refusé. (US 1, 3)
3. Sans table, chaque rôle est tenu par claude-code : le comportement actuel ne change pas, et toute la suite de tests existante reste verte. (US 1)
4. Quand le rôle est tenu par un autre outil, `factory next` affiche une ligne `Outil: <outil>/<modèle>` et la commande `factory delegate <feature> <ticket>` à lancer. (US 4)
5. `factory delegate` construit le prompt à partir du corps de `agents/<rôle>.md` (sans l'en-tête propre à Claude Code), du brief de `factory next` et du commit rouge s'il existe. Il lance la CLI dans le dossier du projet avec `FACTORY_TOOL` et `FACTORY_MODEL`, puis écrit le rapport final dans `.factory/delegate/<feature>-<ticket>-<n>.md` et affiche son chemin. (US 5, 9, 11, 15)
6. Pour un rôle en lecture seule (reviewer, security-reviewer, acceptance-tester), Codex tourne en sandbox `read-only` et Antigravity en mode `plan`, ou dans un équivalent que l'architecte vérifie. Le garde-fou de l'arbre inchangé reste rejoué par `advance`. (US 8)
7. Après un commit rouge accepté, `factory delegate` sur l'étape code du même ticket reprend la conversation enregistrée du développeur. Après une review bloquante, il démarre une conversation neuve. (US 6, 7)
8. Un passage délégué enregistre ses jetons et sa durée par une note `factory usage`, sans que l'orchestrateur les recopie. Une valeur que la CLI ne donne pas est notée « inconnue ». (US 10)
9. Sur un quota épuisé, `factory delegate` sort avec le code 75, écrit la raison et l'heure de remise à zéro si l'outil la donne, et ne compte pas de passage refusé. Ce refus gratuit a un plafond de 3 de suite sur un même ticket : le 4e quota de suite compte une tentative (menace C12). (US 12)
10. `factory delegate --tool <outil> [--model M]` lance ce seul passage avec un autre outil ; la table ne change pas. Le journal note la substitution. (US 13)
11. Au-delà de la durée maximale (défaut 60 minutes, réglable par rôle), `factory delegate` arrête la CLI et sort en erreur ; `advance` compte alors le passage comme refusé. (US 16)
12. Si la CLI de l'outil permet un hook avant chaque commande shell, `factory delegate` y branche le filtre `pre-bash` existant. Sinon, la documentation le dit, et la garantie reste `advance`. (US 14)
13. Le skill `factory-run` décrit les deux voies (outil Agent ou `factory delegate`) selon la ligne `Outil:` de `factory next` ; `AGENTS.md` du gabarit de site dit la même chose. (US 4, 5)

## Implementation Decisions

- **Rôles** : ceux de `factory.machine` (architecte, développeur, reviewer, security-reviewer, acceptance-tester, integrator). L'orchestrateur n'est pas un rôle de la table : c'est la session qui lance `factory-run`.
- **Configuration** : section `[roles.<rôle>]` (`tool`, `model`, `effort`, `timeout_minutes`) dans `config.toml` de l'usine (module `vault`), et dans un `config.toml` du projet sous `.factory/` pour la surcharge. Le cœur pur reçoit la table résolue ; seul un adaptateur lit les fichiers.
- **Adaptateurs d'outil** : un module par CLI derrière une interface commune (lancer, reprendre, lire le rapport final, l'usage, l'identifiant de conversation, détecter le quota). Ils passent par `runner`, seul module autorisé à lancer des processus avec `gitops` (contrat import-linter).
  - **Codex** : `codex exec --json -s <sandbox> -o <rapport> -m <modèle>`, reprise par `codex exec resume <id>`.
  - **Antigravity** : `agy -p --output-format stream-json --model <modèle> --effort <effort>`, avec `--mode plan` pour la lecture seule ; reprise par `--conversation <id>`.
  - **Claude Code**, si un rôle doit être délégué hors sous-agent (relais sur quota) : `claude -p --output-format stream-json`, reprise par `--resume <id>`.
  L'architecte vérifie chaque option sur la version installée, et fixe ces versions.
- **État des conversations** : identifiant de conversation par ticket et par rôle dans `.factory/delegate/`, hors de `state.json`. Le garde-fou ignore ce dossier, et `.gitignore` le liste.
- **Prompt** : un seul texte par rôle, le corps de `agents/<rôle>.md`. Les mentions propres à Claude Code (outils nommés, SendMessage) passent dans l'en-tête ou dans une section que `delegate` retire. Les skills dont un rôle a besoin (`tdd`, `frontend`…) s'installent aussi dans les dossiers de skills de Codex et d'Antigravity (`factory install`).
- **Codes de sortie** : 0 = rapport écrit ; 75 = quota épuisé ; 1 = erreur ou durée dépassée.

## Testing Decisions

- Seam principal : la CLI de l'usine (`factory roles`, `factory next`, `factory delegate`), comme les tests v2 existants.
- Les CLI externes sont remplacées par de faux exécutables dans le `PATH` du test. Ces scripts rejouent des sorties enregistrées : succès, reprise, quota épuisé, blocage. Les vraies sorties de `codex` et `agy` s'enregistrent une fois et se gardent dans `tests/fixtures/`.
- Un test par critère, nommé `critère N`, comme l'exige le garde-fou rouge.
- Un test de fumée manuel, hors CI, mène un ticket réel : agy en développeur, codex en reviewer.

## Out of Scope

- Un autre orchestrateur que Claude Code.
- Plusieurs outils pour un même passage (vote, comparaison).
- Choix automatique de l'outil selon le quota restant.

## Further Notes

- Studio (`~/dev/studio`) lit et écrit la même table par `factory roles` : sa page Paramètres LLM ne fait que la piloter.
- Antigravity n'a jamais tenu le rôle développeur de l'usine. Le premier ticket qu'il mène sert de test ; ses écarts deviennent des leçons (`factory lesson`).
