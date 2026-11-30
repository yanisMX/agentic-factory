# Architecture : Agentic Factory

Status: approved

> Architecture de fonctionnalité : le **plan des travaux**. Le document de projet `docs/architecture.md`, qui décrit l'usine telle qu'elle existe, sera créé à l'intégration à partir de ce plan et de la section 5.

## 1. Objectif et spec

Spec : `docs/features/agentic-factory/spec.md` (approuvée). Objectif : une usine locale, versionnée, qui fait traverser à chaque ticket un cycle TDD à agents spécialisés, dont les règles sont garanties par des scripts déterministes plutôt que par des consignes.

Principe directeur : **la machine décide, le LLM exécute.** Les transitions, verdicts et commits sont produits par du code testé ; les agents produisent du travail et des rapports.

## 2. Plan

### 2.1 Structure du dépôt

```
agentic-factory/
├── factory/                  paquet Python, bibliothèque standard uniquement
│   ├── cli.py                adaptateur : ligne de commande
│   ├── hook.py               adaptateur : hooks Claude Code (stdin JSON → code de sortie)
│   ├── pytest_plugin.py      greffon pytest : issue et type d'exception de chaque test → JSON
│   ├── state.py              état d'une fonctionnalité (state.json) et instantané
│   ├── tickets.py            lecture et écriture des fichiers ticket et review
│   ├── guards/               une règle par agent
│   │   ├── common.py         instantané inchangé, état non falsifié, usine intacte
│   │   ├── test_writer.py
│   │   ├── software_engineer.py
│   │   └── read_only.py      reviewer, security-reviewer, acceptance-tester
│   ├── skeleton.py           vérification des squelettes par AST
│   ├── testdiff.py           nouveaux tests / tests inchangés, test par test
│   ├── vitest.py             tests Vitest d'un projet : lancement, issue, empreinte (ticket 41)
│   ├── gitops.py             appels à git (seul module qui lance git)
│   ├── machine.py            machine à états des tickets (pure, sans E/S)
│   ├── advance.py            guard + commit + statut
│   ├── next_step.py          étape suivante + brief
│   ├── stats.py              défauts bloquants par catégorie
│   ├── init.py               préparation d'un projet
│   └── install.py            liens, sauvegardes, idempotence
├── agents/                   factory-*.md (7 agents)
├── skills/                   skills existants + security-threat-model + factory-run
├── skills/pipeline/ARTIFACTS.md  contrat (voir section 5, ticket 12)
├── standards.md              standards de l'usine
├── templates/                architecture projet et fonctionnalité, standards projet, tickets 00 et 01, CI, Makefile, pyproject
├── tests/                    tests de l'usine
├── docs/
├── install.sh                lanceur : python3 -m factory install
├── Makefile                  make lint / make test / make check
├── pyproject.toml            outils de développement uniquement
├── .github/workflows/ci.yml
├── LICENSES/
└── README.md
```

### 2.2 Le cœur : interfaces publiques

Forme indicative, à affiner au codage (prototype).

```python
# machine.py — pur, sans E/S
def transition(state: TicketState, event: Event) -> TicketState: ...
# Event : GuardPassed(agent) | ReviewRead(kind, verdict, targets_tests) | LimitReached(reason)

# guards/
def check(agent: str, ctx: GuardContext) -> Verdict: ...
# Verdict(ok: bool, reasons: list[str])
# GuardContext : racine du projet, fonctionnalité, ticket, état, instantané

# skeleton.py
def skeleton_violations(before: str | None, after: str, path: str) -> list[Violation]: ...

# testdiff.py
def classify_tests(project: Path, base_ref: str) -> TestDelta: ...
# TestDelta(new_or_changed: set[str], unchanged: set[str], results: dict[str, Outcome])

# advance.py
def advance(project: Path, feature: str, ticket: str) -> AdvanceResult: ...

# next_step.py
def next_step(project: Path, feature: str) -> Step: ...
# Step(agent, ticket, phase, brief_paths, then="factory advance <ticket>") | Stop(reason)

# install.py
def install(repo: Path, home: Path, *, dry_run: bool = False) -> InstallReport: ...
```

Règle : `machine.py` ne fait aucune E/S ; `gitops.py` est le seul module qui lance `git` ; seuls `cli.py` et `hook.py` lisent l'environnement et parlent au terminal.

### 2.3 Adaptateurs

**CLI** (`python3 -m factory …`) :

| Commande | Rôle |
|---|---|
| `install [--dry-run]` | Liens dans `~/.claude`, sauvegarde de l'existant, idempotent |
| `init` | Gabarits et tickets 00 (et 01 si projet existant), jamais d'écrasement |
| `next <feature>` | Affiche l'étape suivante et son brief |
| `guard <agent> <feature> <ticket>` | Verdict seul, sans effet |
| `advance <feature> <ticket>` | Guard, commit, statut ; le seul chemin de transition |
| `stats <feature>` | Défauts bloquants par catégorie |

**Hook** (`python3 "$HOME/.claude/agentic-factory/factory/hook.py" <mode> <agent>`), lit le JSON de Claude Code sur l'entrée standard :

| Mode | Événement | Effet |
|---|---|---|
| `stop` | `Stop` de l'agent (converti en `SubagentStop`) | Lance le même `check` que `advance` ; échec → code 2, raisons sur la sortie d'erreur |
| `pre-bash` | `PreToolUse` sur `Bash` | Refuse `git commit`, `reset`, `stash`, `checkout`/`switch` de branche, `rebase`, `merge`, `push` ; code 2 + explication |

Le hook retrouve la fonctionnalité et le ticket en cours via un fichier `current` écrit par `next` dans le dossier d'état du projet.

### 2.4 État d'une fonctionnalité et machine à états

`docs/features/<slug>/state.json`, écrit uniquement par `advance` et `next`, commité avec le travail :

```json
{
  "feature": "kanban-etape-1",
  "branch": "feature/kanban-etape-1",
  "factory_version": "<commit de l'usine>",
  "tickets": {
    "03": {
      "phase": "code",
      "red_commit": "a1b2c3d",
      "last_commit": "a1b2c3d",
      "stash_fingerprint": "<empreinte>",
      "review_cycles": 0,
      "security_cycles": 0,
      "security_boundary": true
    }
  }
}
```

```
ready ──guard test-writer──► code ──guard software-engineer──► review
review ── clean & !security_boundary ──► done
review ── clean &  security_boundary ──► security-review
review / security-review ── blocking ──► tests-fix (défauts dans les tests) ou code (sinon), cycle + 1
tests-fix ──guard test-writer──► code
cycle > 2 ou limite atteinte ──► blocked
```

Correspondance avec le statut du ticket : `ready` → `ready` ; `code`, `tests-fix`, `review`, `security-review` → `in-progress` ; `done` → `done` ; `blocked` → `blocked`. Un statut de ticket qui ne correspond pas à `state.json` est une falsification.

### 2.5 Commits

Créés par `advance` avec `git commit` sur tout l'arbre de travail validé. Message :

```
factory(03): red — tests écrits

Factory-Agent: factory-test-writer
Factory-Ticket: 03
Factory-Phase: red
```

Phases : `red`, `green`, `review-<n>`, `security-<n>`, `tests-fix-<n>`.

### 2.6 Agents

| Agent | Outils retirés (`disallowedTools`) | Modèle | `maxTurns` initial | Skills préchargés | Hooks |
|---|---|---|---|---|---|
| `factory-architect` | Agent | opus | 40 | codebase-design, domain-modeling | pre-bash |
| `factory-test-writer` | Agent | sonnet | 40 | tdd | stop, pre-bash |
| `factory-software-engineer` | Agent | sonnet | 60 | tdd | stop, pre-bash |
| `factory-reviewer` | Agent, Write, Edit, NotebookEdit | opus | 30 | — | stop, pre-bash |
| `factory-security-reviewer` | Agent, Write, Edit, NotebookEdit | opus | 30 | security-threat-model | stop, pre-bash |
| `factory-acceptance-tester` | Agent, Write, Edit, NotebookEdit | sonnet | 40 | — | stop, pre-bash |
| `factory-integrator` | Agent | sonnet | 40 | — | pre-bash |

Communs aux 7 : `omitClaudeMd: true` ; pas de champ `memory` ; `description` commençant par « Agent du pipeline agentic-factory. À n'utiliser que lorsque l'orchestrateur le demande explicitement pour un ticket. » ; consignes de démarrage : lire les standards de l'usine, puis `docs/standards.md` et `docs/architecture.md` du projet, puis le brief ; rapport final au format du contrat.

L'intégrateur n'a pas de hook `stop` : il n'agit pas sur un ticket mais sur la fonctionnalité, et ses actions irréversibles (push, merge) passent par la validation de l'utilisateur ; `pre-bash` lui refuse `push` et `merge`, que l'orchestrateur exécute après accord.

### 2.7 Brief

Produit par `next`, identique pour tous les agents : agent, fonctionnalité, ticket, phase, liste des fichiers à lire (spec, architecture de la fonctionnalité, ticket, reviews du ticket, commit rouge le cas échéant), et rappel du critère de fin. Pas de contenu recopié : uniquement des chemins, pour garder le brief court et toujours à jour.

### 2.8 Déclaration des squelettes

Dans l'architecture de chaque fonctionnalité, un bloc au format fixe, lu par `guards/test_writer.py` :

````
```factory-skeleton
chemin/relatif/module.py
```
````

Un chemin par ligne, relatif à la racine du projet. Hors de cette liste, le test writer ne peut modifier que des fichiers de test.

### 2.9 Repérage des tests et de leur issue

`pytest_plugin.py`, chargé par `-p`, écrit pour chaque test son identifiant, son issue et le type de l'exception. `testdiff.py` compare la liste et le texte source de chaque test (via AST) entre la référence (`last_commit`) et l'arbre de travail. Nouveaux ou modifiés : rouges, exception `AssertionError` ou `NotImplementedError` uniquement (sauf marqueur justifié `factory_green_ok`). Inchangés : verts.

### 2.10 Installation

`install` crée des liens **élément par élément** :

- `~/.claude/agentic-factory` → dépôt ;
- `~/.claude/agents/factory-*.md` → `agents/` ;
- `~/.claude/skills/<skill>` → `skills/<skill>` pour chaque skill de l'usine ;
- `~/.claude/skills/pipeline` → `pipeline/`.

Tout élément existant non lié au dépôt est déplacé dans `~/.claude/agentic-factory-backup/<horodatage>/`. Jamais touchés : `skills/synced/`, `projects/`, `settings.json`, identifiants. Refuse de s'exécuter sur le vrai dossier personnel quand `FACTORY_TESTING` est défini.

### 2.11 `init`

Détecte projet vide ou existant ; crée `docs/architecture.md`, `docs/standards.md`, `docs/features/socle/` avec le ticket 00 (outillage : `make lint`, `make test`, `make check`, contrats import-linter, configuration gitleaks, CI) et, pour un projet existant, le ticket 01 « documenter l'existant ». Ne crée pas de `CLAUDE.md`. Signale chaque fichier existant au lieu de l'écraser.

### 2.12 Orchestration et mémoire

- Skill `factory-run <feature>` : boucle `next` → lancer l'agent avec le brief → lire le rapport (écrire le fichier de review pour un reviewer) → `advance` → résumé à l'utilisateur. Arrêt sur `blocked`, `needs-input`, fin de fonctionnalité, action irréversible.
- Phase 7 (rétrospective), dans `factory-run` en fin de fonctionnalité : `stats`, lecture des reviews, proposition des règles (défaut apparu au moins 2 fois) et des retraits ; écriture dans `standards.md` de l'usine ou `docs/standards.md` du projet après validation de l'utilisateur uniquement.
- Fichier de review : sections « Standards et spec » et « Sécurité » ; chaque défaut porte une catégorie et une sévérité, pour `stats`.

### 2.13 Contrat `ARTIFACTS.md` — modifications

Agents renommés en `factory-*` ; review à deux sections, nommée `reviews/<ticket>-<cycle>.md` et `reviews/final-security.md` ; `state.json` par fonctionnalité ; marqueur `Security boundary: yes|no` dans les tickets ; phase 3 menée par la session principale ; phase 7 rétrospective ; commits créés par `advance` uniquement.

## 3. Seams de test

1. **Cœur** — `pytest` sur de vrais dépôts Git temporaires et de vrais appels à `pytest` : au moins un test de contournement par règle (test modifié par le software engineer, implémentation dans un squelette, champ de modèle dans un squelette, nouveau test vert sans marqueur, échec sur `ImportError`, ancien test cassé, commit ou stash d'agent, fichier modifié par un agent en lecture seule, statut falsifié, usine modifiée), plus les passages honnêtes et toutes les transitions de `machine.py`.
2. **Adaptateurs** — `hook.py` alimenté par un JSON identique à celui de Claude Code : code de sortie et message ; même verdict que la CLI pour une même situation. `install` sur un faux dossier personnel : liens, sauvegarde, idempotence, `skills/synced/` intact, refus sur le vrai dossier en mode test.
3. **Projet d'essai** — manuel, avec liste de contrôle des contournements à tenter (critère 26).

Définitions d'agents et skills : validateur d'`authoring-skills`.

## 4. Modèle de menaces

Acteurs non fiables : les subagents (erreurs, raccourcis, injection de prompt venue du contenu du projet) et l'orchestrateur LLM (oublis). Acteur fiable : l'utilisateur.

| Menace | Parade |
|---|---|
| Un agent commite, réécrit, `reset`, `stash` ou change de branche | `pre-bash` (prévention) ; instantané comparé par le guard (détection) |
| Le software engineer affaiblit un test | Guard : aucun fichier de test modifié depuis `red_commit` |
| Le test writer écrit l'implémentation | AST sur les squelettes déclarés ; nouveaux tests obligatoirement rouges |
| Un agent falsifie `state.json` ou un statut de ticket | Guard : ces fichiers ne doivent pas différer de `last_commit` après un passage d'agent |
| **Un agent modifie l'usine elle-même** (garde-fous, hooks, agents) via le lien `~/.claude/agentic-factory` | Guard : le dépôt de l'usine doit être propre et à son commit enregistré ; sinon, verdict négatif quel que soit le reste |
| Un agent modifie `.git/hooks` ou la configuration Git du projet | Guard : contrôle des hooks et de la configuration locale de Git ; risque résiduel documenté |
| Le hook laisse passer après 8 blocages | `advance` rejoue le guard ; seul chemin de transition |
| L'orchestrateur oublie une vérification | Transitions uniquement par `advance` ; `next` décide de l'étape |
| Un agent lance d'autres agents | `Agent` retiré à tous |
| Un secret entre dans un dépôt | gitleaks dans `make check` ; `.gitignore` de l'usine |
| `install` écrase des fichiers personnels | Liens élément par élément, sauvegarde horodatée, liste d'exclusions |
| Push, merge ou déploiement non voulus | `pre-bash` les refuse aux agents ; exécution par l'orchestrateur après accord de l'utilisateur |
| Mémoire empoisonnée | Aucune règle écrite sans validation de l'utilisateur ; pas de champ `memory` |

## 5. Changements d'architecture

*(Rempli ticket par ticket par `factory-software-engineer`.)*

**Ticket 01 — socle**
- **Python ≥ 3.11**, développement et CI en 3.12 (géré par `uv`). Le Python système de macOS (3.9, en fin de vie) n'est pas supporté. `install` (ticket 11) enregistrera l'interpréteur et générera un lanceur `~/.claude/agentic-factory-bin/factory-hook` ; les hooks appellent ce lanceur, jamais un `python3` du `PATH`. Remplace la commande de hook de la section 2.3.
- **Nouveau module `runner`** : seul module, avec `gitops`, autorisé à lancer des processus (`make`, `pytest`). Contrat import-linter : `subprocess` interdit dans tout `factory` sauf `gitops` et `runner`. La règle « seul `gitops` lance `git` » reste une règle de revue.
- **`machine` pur** garanti par contrat import-linter (aucun module d'entrée-sortie).
- **`make lint` inclut la détection de secrets** (rapide) ; `make check` = `lint` puis `test`.
- **ruff exclut `docs/`** : il formaterait sinon les blocs de code des documents.
- Outils de développement figés par `uv.lock` ; aucune dépendance d'exécution.

**Ticket 03 — `factory next`**
- `next` **ne modifie pas l'arbre de travail** : sans `state.json`, l'état initial est calculé en mémoire à partir des statuts des tickets ; `advance` l'écrira. Un ticket `in-progress` absent de `state.json` est une incohérence signalée.
- Le pointeur courant est écrit dans **`.git/factory/current.json`**, hors de l'arbre versionné, pour ne pas fausser le garde-fou « arbre inchangé » des agents en lecture seule.
- Un ticket `blocked` arrête toute la fonctionnalité (décision humaine requise) ; un ticket en cours passe avant un nouveau ticket.
- `machine` : `Progress` (phase, cycles, tentatives, raison de blocage) ; événements `GuardPassed`, `AttemptFailed`, `ReviewRead` ; `MAX_CYCLES = 3`, `MAX_ATTEMPTS = 3`. Les commits (`red_commit`, `last_commit`) vivent dans `state.TicketRecord`, hors de la machine.
- **Friction à trancher au ticket 07** : les tests ont besoin des types d'interface (classes de données, événements) ; la règle 4 interdit au test writer champs et énumérations dans un squelette. Piste : autoriser les classes de données déclarées dans l'architecture, la garantie restant « tout nouveau test est rouge ».
- `pytest` : `pythonpath = [".", "tests"]` (le projet n'est pas installé).

**Ticket 04 — garde-fou commun**
- **L'instantané est pris par `next`** (et non « dernier commit d'`advance` », qui n'existe pas avant le premier passage) : `HEAD`, branche, empreinte du stash, empreinte de la configuration et des hooks Git, commit de l'usine. Stocké dans `.git/factory/snapshot.json`. Nouveau module `snapshot`.
- L'instantané porte sur un **ticket**, pas sur un agent : la correspondance agent ↔ passage est vérifiée par le hook (`agent_type` contre `current.json`).
- Racine de l'usine par défaut : le dépôt qui contient le paquet `factory` en cours d'exécution ; une usine non versionnée, avec un nouveau commit ou des modifications non commitées donne toujours un verdict négatif.
- Les tickets peuvent recevoir des notes pendant un passage ; seules leur ligne `Status:` et leur création sont protégées.
- Agents en lecture seule : arbre inchangé, sauf `allowed_paths` (le fichier de review ou de QA attendu, fixé au ticket 09).
- **Risque résiduel** : un agent déterminé, muni d'un shell, peut réécrire `.git/factory/snapshot.json`. Parade partielle : `pre-bash` refusera les commandes visant `.git/` (ticket 10) ; la détection reste celle d'erreurs et de triches ordinaires.

**Ticket 05 — `advance` (commit vert)**
- **Refus = commit de suivi** contenant seulement `state.json` (et le ticket si son statut change), phase `attempt-<n>` ou `blocked`. Le travail refusé reste dans l'arbre pour la tentative suivante ; l'historique montre aussi les refus.
- **Le commit rouge n'est pas stocké** : il est retrouvé dans l'historique par ses lignes de pied (`Factory-Ticket`, `Factory-Phase: red` ou `tests-fix-*`). `advance` ne peut pas inscrire dans `state.json` le hash du commit qu'il est en train de créer.
- Fichier de test : tout chemin sous un dossier `tests`, `conftest.py`, `test_*.py`, `*_test.py`.
- Avant toute transition, `advance` vérifie que la ligne `Status:` du ticket correspond à la phase de `state.json` ; un écart signale un statut modifié hors d'`advance`.
- Après un commit d'`advance` (refus compris), un nouveau `next` est nécessaire avant le passage suivant : l'instantané porte sur `HEAD`.

**Ticket 06 — issue des tests**
- Un test est **nouveau ou modifié** si son empreinte AST (fonction ou méthode de classe `Test*`) diffère de la référence ou n'y existait pas. L'AST ignore commentaires et mise en forme. Limite assumée : un changement de fixture ou d'import au niveau du module ne marque pas les tests qui en dépendent.
- Une erreur de collecte d'un fichier (import, syntaxe) est un résultat attaché au fichier ; elle compte comme nouvelle si le fichier a changé.
- Le plugin `factory.pytest_plugin` est chargé par `-p` avec `PYTHONPATH` pointant vers l'usine ; il écrit un rapport JSON dans `FACTORY_PYTEST_REPORT`. `--continue-on-collection-errors` pour obtenir l'issue des autres tests malgré une erreur de collecte. `runner.run` accepte un `env`.
- Le type d'exception d'une erreur de collecte est lu dans le texte du rapport pytest (dernière ligne `E   XxxError`), faute d'accès à l'exception elle-même.

**Ticket 07 — squelettes**
- Les blocs `factory-skeleton` placés dans une clôture à quatre accents graves (exemples documentés) sont ignorés ; plusieurs blocs s'additionnent.
- Toute modification hors fichiers de test et hors squelettes déclarés est signalée, documentation comprise.
- Permis en plus de la règle 4 : `pass` ou `...` comme corps de classe vide, imports sous `if TYPE_CHECKING:`. Un alias de type au niveau du module (`Event = A | B`) est une instruction de module, donc refusé.
- Jugement par nœud AST : un nœud identique à la référence (au niveau du module ou d'un membre de classe de même nom) n'est pas jugé.
- `is_test_path` déménage dans `testdiff`.
- **Question tranchée le 2026-11-17 : option (a), ticket 17.** La règle 4 interdit au test writer les champs de classes de données et les énumérations, alors que les tests en ont besoin pour s'écrire (constaté aux tickets 03 à 06). Options : (a) l'architecte les déclare et un ticket de préparation les crée avant le rouge ; (b) autoriser les classes de données dont les champs figurent dans l'architecture ; (c) les laisser au software engineer, et les tests du test writer les importent paresseusement. Recommandation : (a), qui garde la règle intacte.

**Ticket 08 — `advance` (commit rouge)**
- Le garde-fou du test writer juge l'arbre par rapport à `HEAD` (l'instantané garantit que `HEAD` n'a pas bougé). Il exige au moins un test nouveau ou modifié.
- Nouveau test : `failed` ou `error` sur `AssertionError`/`NotImplementedError`, ou vert avec `factory_green_ok(reason=...)`. Un nouveau test ignoré (`skip`) est refusé.
- Test supprimé : refusé en phase `ready`, permis en `tests-fix` (la review peut le demander).
- Commit de correction des tests : `tests-fix-<n>`, `n` compté dans l'historique du ticket. `red_commit` n'est jamais écrit : `next` le retrouve (dernier `red` ou `tests-fix-*`) via `gitops.latest_red`.
- Commande pytest : `uv run pytest` si le projet a un `pyproject.toml`, sinon l'interpréteur courant (`runner.pytest_command`).
- Le garde-fou lit la phase courante dans l'état (`guards.current_phase`), pour que CLI, hook et `advance` donnent le même verdict.
- **À partir d'ici, le cycle rouge → vert est vérifié par l'usine.** Les tickets suivants l'utilisent à la main sur ce dépôt : `factory next` / `factory advance` ne s'appliquent pas encore à l'usine elle-même (son `state.json` n'existe pas et ses tickets 01 à 07 ont été faits à la main).

**Ticket 09 — reviews et statistiques**
- Format d'un défaut, une ligne : `- [blocking|minor] [catégorie] [tests]? texte`. `[tests]` sur un défaut bloquant renvoie le ticket en `tests-fix`. Ligne `Status: clean|blocking` obligatoire et cohérente avec les défauts (clean sans bloquant, blocking avec au moins un).
- Fichiers par passage : `reviews/<ticket>-<n>.md` (review) et `reviews/<ticket>-security-<n>.md` (sécurité d'un ticket marqué). `final-security.md` reste la review de fin de fonctionnalité, menée par `factory-run` (ticket 14), hors d'`advance`.
- Nouveau module `reviews` (au lieu de `tickets`). `guards.build_context` donne aux agents de review le droit d'écrire leur fichier attendu, pour la CLI, le hook et `advance`.
- Review absente ou mal formée : tentative comptée, phase inchangée.

**Ticket 10 — hook**
- Module `factory/hook.py`, appelé par le lanceur d'`install` (`python -m factory.hook <mode> <agent>`). Racine du projet : `git rev-parse --show-toplevel` depuis `cwd`.
- `stop` refuse si l'agent déclaré ou `agent_type` diffère de l'agent de `current.json` ; même `check` et même `build_context` que la CLI `guard`.
- `pre-bash` refuse aussi `cherry-pick`, `revert`, `am`, `update-ref`, `commit-tree`, et tout argument visant `.git/` (protection de l'instantané). `git checkout` n'est permis qu'avec `--` (restauration de fichier). Analyse : découpage sur `; && || | & ( ) $( \``, `shlex`, options globales de Git (`-C`, `-c`…) sautées, chaînes imbriquées (`sh -c '…'`) analysées récursivement.
- En cas de doute (JSON illisible, `cwd` hors dépôt, `current.json` illisible), le hook refuse.

**Ticket 11 — installation**
- Lanceur généré `~/.claude/agentic-factory-bin/factory-hook` : `PYTHONPATH` vers le dépôt, interpréteur enregistré à l'installation (celui qui lance `install`, en pratique `.venv` d'`uv`), `-m factory.hook`.
- Protégés en plus : `settings.local.json`, `credentials.json`. Un lien dont la cible est un chemin protégé, ou qui le contiendrait, est ignoré et signalé (`ignoré (protégé)`).
- Le dossier de sauvegarde horodaté n'est créé que s'il sert ; suffixe `-n` si l'horodatage existe déjà.
- `install.sh` passe par `uv run` si `uv` est présent, sinon `python3`. Option `--home` pour viser un dossier factice.
- Les liens orphelins (élément retiré du dépôt) ne sont pas nettoyés : à traiter si le besoin apparaît.

**Ticket 12 — contrat, standards, sécurité**
- **Le contrat est dans `skills/pipeline/ARTIFACTS.md`**, pas dans `pipeline/` à la racine : les skills y renvoient par `../pipeline/ARTIFACTS.md`, et un lien symbolique se résout physiquement dans le dépôt. `install` le lie comme les autres skills.
- Contrat et skills en anglais (lus par les agents, cohérents avec les skills repris) ; standards en français (validés par l'élève).
- Les agents en lecture seule rendent leurs constats dans leur rapport ; la session principale les recopie dans le fichier de review attendu, puis lance `advance` (qui autorise précisément ce fichier, ticket 09).
- `skills/` est exclu de ruff (code repris, non maintenu ici) ; gitleaks le parcourt.
- Corrections dans les skills repris : `researcher` → subagent `Explore`, `qa-verifier` → `factory-acceptance-tester`, et `SUBAGENT-FORMAT.md` corrigé (un subagent peut en lancer d'autres ; `disallowedTools: Agent`, `omitClaudeMd`).

**Ticket 13 — agents**
- **Chaque agent a une liste `tools` explicite** en plus de `disallowedTools` : sans elle, il hériterait des outils MCP de la session (par exemple l'API GitHub, qui permettrait d'écrire ou de pousser sans passer par `pre-bash` ni par l'arbre local). Lecture seule : `Read, Grep, Glob, Bash` ; écriture : avec `Write, Edit`.
- Conséquence : le testeur d'acceptation n'a pas d'outil de navigateur MCP ; il passe par l'outillage du projet (par exemple Playwright via `Bash`). À revoir au projet d'essai si une interface l'exige.
- Hooks en frontmatter au format vérifié par le spike : `Stop` sans matcher, `PreToolUse` avec `matcher: Bash`, commande `"$HOME/.claude/agentic-factory-bin/factory-hook" <mode> <agent>`.
- Consignes en anglais, comme le contrat ; la phrase de garde de la description reste en français (section 2.6).
- Les agents lisent les standards de l'usine par `~/.claude/agentic-factory/standards.md` (lien posé par `install`).

**Ticket 14 — `factory-run`**
- Le skill appelle la CLI par un **lanceur** `~/.claude/agentic-factory-bin/factory`, généré par `install` comme celui du hook : depuis un projet, `python3 -m factory` ne trouve pas le paquet, et le `python3` du système peut être trop ancien. Ajouté à `install` par un cycle de suivi du ticket 11.
- Les phases 5 et 6 (`final-security.md`, `qa-report.md`) et l'intégration sont menées par le skill, hors d'`advance` : elles portent sur la fonctionnalité, pas sur un ticket. Un défaut bloquant ou un échec d'acceptation devient un nouveau ticket, avec l'accord de l'utilisateur.
- Un résultat partiel (`maxTurns`) n'est jamais recopié ; `advance` est lancé quand même pour compter le passage refusé.

**Ticket 15 — `init` et gabarits**
- Gabarits dans `templates/` : architecture de projet (10 sections), architecture de fonctionnalité (6 sections, lien vers la spec en en-tête, bloc `factory-skeleton` dans « Interfaces »), standards de projet, tickets 00 et 01, `Makefile.bootstrap`, et `templates/python/` (Makefile et CI de l'usine, point de départ du ticket 00).
- **`init` crée un `Makefile` d'amorce** (`lint` qui réussit sans rien vérifier, `test` = pytest) : sans lui, le garde-fou du test writer ne peut pas lancer `make lint` sur le ticket 00. Le ticket 00 le remplace.
- Projet existant : tout fichier hors `.git`, `.gitignore`, README et licence (un dossier `docs` vide ne compte pas).
- **Question tranchée le 2026-11-17 : option (b), ticket 18.** Le ticket 01 « documenter l'existant » n'a ni code ni test, donc ne peut pas suivre le cycle TDD. Il est créé en `draft` et mené par `factory-architect` depuis `factory-run`. Options : (a) le laisser hors cycle comme aujourd'hui (mais la fonctionnalité `socle` ne sera jamais « terminée » pour `next`) ; (b) ajouter une phase « documentation » à la machine (agent architecte, garde-fou : seuls des documents modifiés). Recommandation : (b), petit ticket dédié.

**Ticket 19 — phases de fin de fonctionnalité (écart 7 du projet d'essai)**
- Pseudo-ticket **`final`** : quand tous les tickets sont `done`, `next` propose la phase de fonctionnalité courante, écrit `current.json` et l'instantané avec `ticket: final`. Le hook `stop` accepte donc le security reviewer final et le testeur d'acceptation.
- `state.json` gagne `feature_phase` (`final-security` → `acceptance` → `integration` → `done`, ou `needs-ticket`), `final_cycles`, `qa_cycles`, `tickets_at_block`. Transitions pures dans `machine.next_feature_phase`.
- Fichiers attendus : `reviews/final-security.md` puis `final-security-<n>.md`, `qa-report.md` puis `qa-report-<n>.md` (`Status: pass|fail`). Commits `final-security-<n>`, `qa-<n>`, `integration`.
- `needs-ticket` arrête `next` ; la sécurité finale reprend dès qu'un ticket a été ajouté puis terminé.
- Garde-fou de l'intégrateur (`guards/integrator.py`) : seuls des fichiers `docs/` ou `*.md` modifiés, `make check` vert.
- Un refus en phase de fonctionnalité ne crée pas de commit ni ne compte de tentative : le refus s'affiche et le passage est relancé.
- La fonctionnalité n'est « terminée » qu'après l'intégration (le test du ticket 03 a suivi).

**Ticket 21 — architecture du socle, `Kind`**
- `init` crée `docs/features/socle/architecture.md` depuis le gabarit de fonctionnalité : le software engineer du ticket 00 y note ses changements (écart 4).
- Ligne facultative `Kind: feature | tooling | docs` dans un ticket (`feature` par défaut) ; le ticket 00 généré est `tooling`, le 01 `docs`. Lue par les tickets 18 et 20.

**Ticket 20 — configuration inchangée (écarts 3 et 5)**
- Le garde-fou du software engineer refuse, depuis le commit rouge, toute modification des fichiers de configuration des contrôles (`Makefile`, `.gitleaks.toml`, `.importlinter`, `ruff.toml`, `mypy.ini`, `pytest.ini`, `setup.cfg`, `tox.ini`, `.pre-commit-config.yaml`, `.github/workflows/*`) et de la table `[tool]` de `pyproject.toml`. Les dépendances (`[project]`) restent libres.
- Exemption : ticket `Kind: tooling`. Module `guards/config.py`.
- Le test writer était déjà borné aux tests et aux squelettes ; la règle ne concerne donc que le software engineer.

**Ticket 18 — tickets de l'architecte (`Kind: docs`)**
- Un ticket `ready` de type `docs` (ou `prep`, ticket 17) est confié par `next` à `factory-architect`, en phase `docs` ; un seul passage, puis `done` (`machine.architect_transition`). Commit `factory(NN): docs`.
- Garde-fou (`guards/architect.py`) : règles communes et seuls des documents modifiés (`docs/` ou `*.md`).
- Pas de hook `stop` pour l'architecte : il travaille aussi en phase 2, hors ticket ; la garantie est `advance`.
- Le ticket 01 généré par `init` devient `ready` (bloqué par 00) : la fonctionnalité `socle` d'un projet existant peut se terminer.

**Ticket 17 — ticket de préparation (`Kind: prep`)**
- Mené par l'architecte comme un ticket `docs` (phase `prep`, un passage, commit `factory(NN): prep`). Il précède, par `Blocked by`, les tickets dont les tests ont besoin des types.
- Garde-fou (`guards/prep.py`) : aucun test modifié ; fichiers source limités aux squelettes déclarés ; contenu jugé par `skeleton_violations(allow_types=True)`, qui accepte en plus champs de classe, membres d'énumération, alias de type et constantes **sans appel** ; méthodes et fonctions restent à corps squelette ; `make check` vert.
- La règle 4 reste intacte pour le test writer : la question ouverte du ticket 07 est close.

**Ticket 23 — verdict de l'intégrateur (écart 8)**
- L'orchestrateur écrit le verdict de l'intégrateur dans `integration-report.md` (puis `integration-report-<n>.md`), `Status: ready | blocked`, exigé et lu par `advance` (`reviews.parse_integration`). `blocked` → `needs-ticket`, comme la sécurité finale et l'acceptation. Compteur `integration_cycles`, commits `integration-<n>`.
- Une CI illisible faute de remote est une note, pas un `blocked` (consigne de l'agent).

**Ticket 25 — numéro de review (écart 13)**
- Le fichier attendu et l'étiquette de commit d'une review sont numérotés d'après les passages déjà commités (`review-<n>`, `security-<n>` dans les lignes de pied), au moins égal au compteur de blocages (`reviews.review_number`). Le compteur `review_cycles` ne sert plus qu'à la limite de 3 reviews bloquantes.

**Ticket 28 — commits cherchés par fonctionnalité**
- Chaque commit d'`advance` porte `Factory-Feature: <slug>` (`advance._message`, passages, refus et phases finales).
- `gitops.factory_commits(project, feature, ticket)` ne garde que les commits de la fonctionnalité ; `latest_red`, `reviews.review_number`, le numéro `tests-fix-N` d'`advance` et le garde-fou du software engineer passent la fonctionnalité.
- Ancien commit sans `Factory-Feature` : attribué à la fonctionnalité dont il a modifié `state.json` (advance l'écrit à chaque passage), jamais à une autre. Plus sûr que la borne « après `docs(<slug>): plan` », que le socle n'a pas.

**Ticket 27 — changements d'architecture vérifiés**
- Nouveau module `guards/architecture_note.py`, appelé par le garde-fou du software engineer (phase `code` seulement).
- Fichier source : extension de code connue (`CODE_SUFFIXES`), hors `docs/` et hors tests. Mentionné : son chemin relatif apparaît tel quel dans l'`architecture.md` de la fonctionnalité.
- Le passage se mesure contre HEAD (= l'instantané de `next`). Un fichier source modifié ou ajouté non mentionné est refusé, sauf si la section « Changements d'architecture » (titre `## [N.] Changements d'architecture`) diffère de HEAD.

**Ticket 29 — un seul agent développeur, passages mesurés**
- `factory-developer` remplace `factory-test-writer` et `factory-software-engineer` (7 → 6 agents). `machine._AGENTS` le nomme pour `ready`, `tests-fix` et `code`. `guards.check` choisit la règle par la phase du ticket : `ready`/`tests-fix` → `check_test_writer`, `code` → `check_software_engineer`, toute autre phase est refusée. Les modules de garde-fou gardent leur nom : ce sont les règles de chaque étape.
- L'orchestrateur reprend le même agent par SendMessage après un commit rouge accepté ; il lance un agent neuf dans tous les autres cas, en particulier après une review bloquante.
- `advance(..., tokens, duration_ms)` et la CLI `--tokens/--duration-ms` écrivent `Factory-Tokens` et `Factory-Duration-Ms`. Une valeur qui n'est pas un entier ≥ 0 est refusée avant tout commit.
- `gitops.feature_commits(project, feature)` (lignes `Factory-*` de chaque commit de la fonctionnalité) ; `factory_commits` en est le filtre par ticket. `stats.pass_stats` compte par agent les passages, les refus (`attempt-*`, `blocked`), les jetons et la durée. Une valeur absente compte comme « inconnue », jamais comme 0.
- `install` retire de `~/.claude/agents` les liens qui visent `agents/` de l'usine vers un fichier disparu (action `unlink`), et rien d'autre.
- Constats du spike (Claude Code 2.1.326, `claude -p --agents <json>`, 2026-11-18) :
  - le hook `SubagentStop` se déclenche à la fin de chaque passage d'un agent repris, avec le même `agent_id` et le même `agent_type` ;
  - `maxTurns` est compté par reprise, pas en cumul, donc 60 suffit ;
  - l'usage (`total_tokens`, `tool_uses`, `duration_ms`) de la notification est celui du seul passage, sans double comptage.

**Ticket 30 — usage rattaché après coup**
- `usage.record_usage` (CLI `factory usage`) écrit les lignes `Factory-Tokens`/`Factory-Duration-Ms` dans une note Git, `refs/notes/factory`, sur le dernier passage d'agent du ticket (les commits `manuel` sont ignorés).
- Une note ne déplace ni `HEAD` ni l'arbre de travail : la commande reste sûre entre `next` et `advance`. Un commit dédié ferait refuser le passage (« HEAD a changé »).
- `gitops.feature_commits` fusionne la note avec les lignes du commit. `pass_stats` ne change pas.
- Le filtre `pre-bash` refuse `git notes` aux agents.
- Limites : `git push` n'envoie pas les notes (`git push origin refs/notes/factory`). Une réécriture d'historique (rebase, amend) les perd.

- Ticket 41 : `factory/vitest.py`. Le garde lance aussi Vitest quand un `package.json` du projet déclare `vitest` (rapport JSON, `--outputFile`), et fusionne ses résultats avec ceux de pytest. Identifiant : `<fichier>::<describe> > … > <titre>`. Marqueur vert d'avance : méta `factory_green_ok` du test (`task.meta.factory_green_ok = "raison"`). `Error: not implemented` vaut `NotImplementedError` ; `TestingLibraryElementError` (élément attendu introuvable) est une raison rouge admise. Empreinte d'un test TypeScript : texte de l'appel `it`/`test` jusqu'à sa parenthèse fermante, espaces normalisés (lecture par lignes, pas d'analyse syntaxique). Squelette TypeScript : lecture par lignes (imports, types, signatures sur une ligne, `throw new Error("not implemented")`). `is_test_path` reconnaît `*.test.*` et `*.spec.*`.
- Ticket 42 : `guards/config.py` reconnaît la configuration d'un front où qu'elle soit (hors `node_modules`) : `package.json`, verrous, `eslint.config.*`, `.eslintrc*`, `tsconfig*.json`, `vite.config.*`, `vitest.config.*`, `.nvmrc`, `.npmrc`. Ces fichiers ne comptent pas comme source pour la note d'architecture (F-009).

## 6. Questions ouvertes

1. Les valeurs de `maxTurns` sont des points de départ, à calibrer sur le projet d'essai.
2. Plateformes : macOS et Linux ; Windows hors périmètre.
3. Construction de l'usine : sans usine pour vérifier l'usine, les premiers tickets (cœur, guards, `advance`) sont faits avec la même discipline (tests d'abord, commits séparés rouge et vert) mais sans garde-fou automatique ; l'usine se vérifie elle-même dès que `advance` existe.

### Constats du spike des hooks (ticket 02, Claude Code 2.1.326, 2026-11-17)

Méthode : agents jetables dans `~/.claude/agents`, lancés depuis une session `claude -p` séparée, hooks qui journalisent leur entrée ; dépôt Git jetable.

| Point vérifié | Constat | Conséquence |
|---|---|---|
| Chargement des agents | Un agent créé pendant une session **n'est pas visible** dans cette session ; il l'est dans une session lancée après | Après `factory install`, **relancer Claude Code** ; à écrire dans le README et dans la sortie d'`install` |
| `Stop` déclaré dans un agent | Reçu comme `SubagentStop` ; le code 2 empêche l'agent de terminer et la sortie d'erreur lui est transmise comme consigne | Conforme à 2.3 |
| `stop_hook_active` | `false` au premier appel, `true` aux appels suivants causés par un blocage | Disponible pour le hook, non nécessaire : le verdict ne dépend que de l'état du dépôt |
| `PreToolUse` sur `Bash` | Reçoit `tool_input.command` ; le code 2 refuse la commande et l'agent reçoit le message | Conforme à `pre-bash` |
| Données reçues | `agent_type` = `name` de l'agent, `agent_id`, `cwd` (dossier de la session), `session_id`, `transcript_path` ; `SubagentStop` ajoute `last_assistant_message` et `agent_transcript_path` | Le hook trouve la racine du projet par `cwd` ; le fichier `current` reste nécessaire pour la fonctionnalité et le ticket |
| `$HOME` | Développé dans la commande du hook | Le lanceur `~/.claude/agentic-factory-bin/factory-hook` est adressable par `$HOME` |
| `omitClaudeMd: true` | L'agent ne voit aucune consigne de `CLAUDE.md` | Conforme à 2.6 |
| `disallowedTools: Agent` + `tools: Bash` | L'agent ne dispose que de `Bash` | Conforme à 2.6 |
| `maxTurns` | Compte des **tours du modèle**, pas des appels d'outils : avec `maxTurns: 3`, 7 appels `Bash` ont eu lieu. À la limite, l'agent est **arrêté et son résultat marqué partiel**, même si le hook `Stop` bloque | `maxTurns` borne le coût d'un passage mais **contourne le hook** : un résultat partiel n'est jamais une fin valide. `advance` rejoue le guard ; `factory-run` traite un résultat partiel comme un passage à relancer, et la limite d'itérations est comptée par `advance` dans `state.json` (passages par phase), pas par `maxTurns` |
| Plafond de 8 blocages consécutifs | Non observé : `maxTurns` a arrêté l'agent avant | Reste documenté, non vérifié ; sans effet sur la conception puisque `advance` garantit la règle |

Décision ajoutée : `state.json` compte, par ticket et par phase, les passages d'agent (`attempts`) ; au-delà de 3 passages sans transition, le ticket passe `blocked` (raison : limite d'itérations).

```factory-skeleton
factory/machine.py
factory/state.py
factory/tickets.py
factory/gitops.py
factory/skeleton.py
factory/testdiff.py
factory/guards/common.py
factory/guards/test_writer.py
factory/guards/software_engineer.py
factory/guards/read_only.py
factory/advance.py
factory/next_step.py
factory/stats.py
factory/usage.py
factory/init.py
factory/install.py
```
