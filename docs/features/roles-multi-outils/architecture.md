# Architecture : un outil d'agent par rôle

Status: approved
Spec : [spec.md](spec.md)

Architecture du projet : `docs/features/agentic-factory/architecture.md` (il n'y a pas de `docs/architecture.md` à la racine). Ce document en suit les règles : `machine` pur, seuls `gitops` et `runner` lancent des processus, seuls `cli` et `hook` parlent au terminal.

## Plan

### Idée générale

La table des rôles dit quel outil tient chaque rôle. `factory next` affiche l'outil. Pour un rôle tenu par Claude Code, rien ne change. Pour un autre outil, l'orchestrateur lance `factory delegate`, qui :

1. prépare le passage (`delegate.prepare`) : relit l'étape en cours, résout le réglage du rôle, construit le prompt, décide reprise ou conversation neuve ;
2. le confie à un **lanceur** (`Launcher`) : local (adaptateur d'outil + `runner`), ou courtier par socket Unix (Studio) ;
3. le termine (`delegate.finish`) : rapport, conversation, usage en attente, journal, code de sortie.

`factory advance` reste le seul juge. Il lit en plus le « passage en attente » laissé par `delegate` : usage du passage, et issue (durée dépassée, quota).

### Ordre des tickets

| # | Ticket | Kind | Security boundary |
|---|--------|------|-------------------|
| 00 | Enregistrer les vraies sorties des trois CLI (manuel, hors pipeline, voir « Questions ouvertes » 1) | — | — |
| 01 | Contrats import-linter (`roles`, `prompt`, `tools` purs ; `socket` confiné à `launch`) ; `.factory/` dans `.gitignore` de l'usine et des gabarits `python`, `site`, `socle` | tooling | yes (chaîne de contrôle) |
| 02 | Types d'interface (section « Interfaces ») et squelettes | prep | no |
| 03 | Table des rôles : `roles`, `roles_store`, `factory roles`, `factory roles set` ; correction de `vault.set_config` | feature | yes (entrée écrite dans un fichier de configuration lu par l'usine) |
| 04 | `factory next` affiche l'outil et la commande ; `next_step` séparé en `plan_step` (lecture) et `next_step` (enregistrement) | feature | no |
| 05 | Adaptateurs purs `tools.codex`, `tools.agy`, `tools.claude` : ligne de commande, environnement, lecture du flux, quota, réponse de hook | feature | yes (sortie de modèle non fiable, options passées à une CLI tierce) |
| 06 | `runner.run_bounded`, `launch.LocalLauncher`, `delegate.prepare/finish`, CLI `factory delegate` (rapport, `--tool`, durée maximale, quota, journal, verrou) | feature | yes (lancement de processus, environnement, sortie de modèle) |
| 07 | Conversations : reprise après le commit rouge, conversation neuve après une review bloquante | feature | yes (identifiant lu dans un dossier modifiable par un agent, passé en argument) |
| 08 | `advance` lit le passage en attente : usage, durée dépassée = refus compté, quota = refus non compté | feature | yes (autorité d'`advance`) |
| 09 | Lecture seule et hooks : sandbox des reviewers, `factory-hook pre-bash --tool`, empreinte de la configuration des rôles et de `.git/info/exclude` dans l'instantané | feature | yes (isolation, garde-fous) |
| 10 | `launch.SocketLauncher` : `FACTORY_DELEGATE_SOCKET` (client seul) | feature | yes (frontière entre utilisateurs système dans Studio) |
| 11 | `factory install` : skills dans les dossiers de Codex et d'Antigravity, sans toucher leurs identifiants ni leur configuration | feature | yes (dossiers d'identifiants d'autres outils) |
| 12 | Documentation : `factory-run`, `AGENTS.md.tmpl`, marqueurs Claude Code dans `agents/*.md`, README | docs | no |

Dépendances : 02 après 01 ; 03 à 05 après 02 ; 06 après 03, 04, 05 ; 07, 08, 09, 10 après 06 ; 11 et 12 en dernier. Le ticket 00 précède 05 : les tests des adaptateurs rejouent ses sorties.

### Vérifications faites sur les CLI installées

Méthode : `--help` des commandes et sous-commandes, `agy changelog` (sous-commande documentée, sans prompt), et chaînes des binaires quand l'aide se tait. Aucun prompt lancé. « Aide » = confirmé par l'aide ; « changelog » = confirmé par le journal des versions d'agy ; « binaire » = chaîne trouvée dans l'exécutable, **à confirmer par le ticket 00**.

**Codex — codex-cli 0.174.0** (`/opt/homebrew/bin/codex`)

| Point | Constat | Source |
|---|---|---|
| Lancement | `codex exec [OPTIONS] [PROMPT]` ; prompt `-` ou absent = lu sur l'entrée standard | aide |
| Modèle | `-m, --model <MODEL>` | aide |
| Effort | pas d'option dédiée ; `-c model_reasoning_effort="<e>"` (nommé dans l'aide de `--remote`) ; valeurs admises non listées | aide (clé), valeurs à confirmer |
| Sandbox | `-s, --sandbox read-only \| workspace-write \| danger-full-access` | aide |
| Dossier | `-C, --cd <DIR>` ; `--add-dir <DIR>` = dossier écrivable en plus (effet sous `read-only` inconnu) | aide |
| Sortie | `--json` = événements JSONL sur la sortie standard | aide |
| Dernier message | `-o, --output-last-message <FILE>` | aide |
| Reprise | `codex exec resume [SESSION_ID] [PROMPT]` ; accepte `-m`, `--json`, `-o`, `-c`, mais **pas `-s`** : la sandbox d'une reprise passe par `-c sandbox_mode="..."` | aide |
| Identifiant de conversation | non documenté dans l'aide (UUID attendu par `resume`) ; à lire dans le flux `--json` | ticket 00 |
| Usage (jetons) | non documenté dans l'aide ; attendu dans un événement de fin de tour du flux `--json` | ticket 00 |
| Quota épuisé | non documenté ; le binaire contient les codes `usage_limit_exceeded`, `rate_limit_exceeded` et l'état `usage_limited` ; heure de remise à zéro inconnue | binaire |
| Hook avant commande | fonction `hooks` « stable, true » (`codex features list`) ; événement `PreToolUse` et message « Command blocked by PreToolUse hook » dans le binaire ; hooks utilisateur dans `~/.codex/hooks.json`, au même format que Claude Code ; option `--dangerously-bypass-hook-trust` : un hook doit être « approuvé » | aide + binaire |
| Skills | `$CODEX_HOME/skills/<nom>` (défaut `~/.codex/skills`) | binaire |
| Profil | `-p, --profile <nom>` superpose `$CODEX_HOME/<nom>.config.toml` à la configuration de l'utilisateur | aide |

**Antigravity — agy 1.5.25** (`~/.local/bin/agy`)

| Point | Constat | Source |
|---|---|---|
| Lancement | `agy -p "<prompt>"` (`--print`) | aide |
| Modèle, effort | `--model <m>`, `--effort low\|medium\|high\|xhigh\|max` ; un `--model` inconnu fait échouer `-p` avec la liste des modèles | aide + changelog |
| Mode | `--mode accept-edits \| auto \| plan` ; `-p` démarre en `auto` par défaut ; `--sandbox` = terminal restreint | aide + changelog |
| Sortie | `--output-format text\|json\|stream-json` ; événements `init`, `step_update`, `result` ; `result` porte `status`, `error`, `finished_reason` (`print_timeout`, `interrupted`, `error`) et un objet d'usage avec les jetons | aide + changelog |
| Reprise | `--conversation <id>` (alias `-r`, `--resume`) ; un identifiant inconnu sort en erreur sans créer de conversation | aide + changelog |
| Identifiant de conversation | présent dans le flux (`conversation_id` pour les sous-agents) ; champ exact de la conversation principale à lire au ticket 00 | changelog |
| Durée | `--print-timeout` rend la **réponse partielle avec un code 0** : ne pas l'utiliser, la durée est bornée par `runner` | changelog |
| Codes de sortie | erreur de modèle après une réponse partielle = code 3 et ligne `AGY_ERROR` ; échec serveur = code non nul | changelog |
| Quota épuisé | messages « 5-hour usage limit reached » et « You have exhausted your quota on this model. » ; `agy usage --json` donne le quota **sans démarrer de conversation ni consommer de quota**, heures de remise à zéro en UTC | changelog + aide de `agy usage` |
| Hook avant commande | `PreToolUse` dans `~/.gemini/config/hooks.json` (utilisateur) ou `<projet>/.agents/hooks.json` ; entrée JSON avec `hookEventName`, `cwd`, `toolCall` ; **refus = code 0 et `{"decision": "deny"}`** ; une erreur du hook (binaire absent, délai, JSON illisible) **laisse passer** | changelog |
| `--settings` | objet JSON de clés de `settings.json`, pour la session seulement ; `settings.json` contient `permissions` ; aucune preuve que `hooks` y soit admis | aide + clés du fichier |
| Skills | `<projet>/.agents/skills/<nom>/`, `~/.gemini/config/skills/<nom>/`, et `~/.agents/skills` (partagé, priorité à `~/.gemini`) | binaire + changelog |
| Protection intégrée | lecture et écriture de `.env`, `.git`, `~/.gemini` protégées dans tous les modes ; le sandbox du terminal bloque la lecture de `~/.config` | changelog |

**Claude Code — 2.1.337**, pour le relais sur quota (`--tool claude-code`) : `claude -p`, `--output-format stream-json` (avec `--verbose`), `--model`, `--effort`, `--resume <id>`, `--session-id <uuid>` (l'usine choisit l'identifiant), `--agent <agent>`, `--settings <json>` (hooks connus, même format que `settings.json`). Source : aide.

### Décisions sur les CLI

- **Effort Codex** : `-c model_reasoning_effort="<e>"`. Les valeurs admises par outil sont une constante de `tools` (lue par la validation de `roles set`, F-018).
- **Prompt** : sur l'entrée standard pour Codex (`-`) et Claude Code (`-p` sans argument) ; en argument pour agy, faute de lecture de l'entrée standard documentée en mode `text`. Un prompt en argument est visible par `ps` : risque accepté en local (un seul utilisateur), à revoir dans Studio (question 6).
- **Durée** : jamais `--print-timeout` d'agy. `runner.run_bounded` lance la CLI dans son propre groupe de processus et le tue entier à l'échéance.
- **Rapport** : Codex : dernier `agent_message` du flux JSON, sans `-o` (ticket 20) ; agy et Claude Code le donnent dans l'événement `result`. `delegate.finish` écrit seul le fichier final.
- **Version** : chaque adaptateur déclare la version vérifiée (`codex 0.174`, `agy 1.5`, `claude 2.1`). `delegate` lit `<outil> --version` ; une autre version donne un avertissement au journal, pas un refus (les CLI se mettent à jour seules).

## Interfaces

### Vue d'ensemble

```
cli ──► roles_store ──► roles (pur)            factory roles, roles set, next, delegate
cli ──► next_step.plan_step / next_step
cli ──► delegate.prepare ──► prompt (pur), roles (pur), conversations
     ──► Launcher.launch ──► LocalLauncher ──► tools.<outil> (pur) + runner.run_bounded
                         └─► SocketLauncher ──► courtier Studio (FACTORY_DELEGATE_SOCKET)
     ──► delegate.finish ──► rapport, conversations, pending, journal, lock
advance ──► pending (usage, issue du passage)
hook pre-bash --tool <outil> ──► tools.<outil>.hook_command / hook_reply
```

### `factory/machine.py` (modifié, pur)

```python
ROLES: tuple[str, ...] = ("architect", "developer", "reviewer", "security-reviewer",
                          "acceptance-tester", "integrator")
def role_of(agent: str) -> str: ...      # "factory-developer" → "developer"
READ_ONLY_ROLES = ("reviewer", "security-reviewer", "acceptance-tester")
```

Source unique des rôles : `roles`, `delegate` et la CLI la lisent. `READ_ONLY_ROLES` reprend `guards.READ_ONLY_AGENTS` (à faire pointer dessus).

### `factory/roles.py` (nouveau, pur, contrat import-linter comme `machine`)

Le cœur de la table. Il reçoit des documents TOML déjà lus (des `dict`), jamais un chemin.

```python
TOOLS = ("claude-code", "codex", "agy")
DEFAULT_TIMEOUT_MINUTES = 60

@dataclass(frozen=True)
class RoleSetting:
    tool: str                 # dans TOOLS
    model: str | None         # None = défaut de l'outil (ou du frontmatter pour claude-code)
    effort: str | None        # None = défaut de l'outil
    timeout_minutes: int      # > 0
    source: str               # "défaut" | "usine" | "projet"

RoleTable = Mapping[str, RoleSetting]   # une entrée par rôle de machine.ROLES

class RoleError(Exception): ...         # rôle, outil, effort ou durée refusé

def resolve(factory_doc: Mapping[str, object], project_doc: Mapping[str, object]) -> RoleTable
def validate(role: str, tool: str, model: str | None, effort: str | None,
             timeout_minutes: int | None) -> None          # lève RoleError
def effective(table: RoleTable, role: str, tool: str | None = None,
              model: str | None = None) -> RoleSetting     # --tool / --model pour un passage
def is_delegated(setting: RoleSetting) -> bool             # tool != "claude-code"
```

Règles :
- Sans entrée, un rôle vaut `RoleSetting("claude-code", None, None, 60, "défaut")` (critère 3).
- Une section `[roles.<rôle>]` du projet **remplace toute** l'entrée de l'usine pour ce rôle. Une fusion clé par clé mélangerait le modèle d'un outil avec un autre outil.
- `effective(..., tool=X)` sans `model` prend le modèle de la table seulement si l'outil est le même ; sinon `None`. Le délai reste celui du rôle.
- Valeurs d'effort admises par outil : constante `tools.EFFORTS` (agy : `low, medium, high, xhigh, max` ; Codex et Claude Code : à confirmer au ticket 00). Le modèle reste un texte libre (question 4).
- Un modèle ou un effort contient au plus 100 caractères parmi `[A-Za-z0-9._:/-]` : il est écrit dans un fichier TOML et passé en argument à une CLI.

### `factory/roles_store.py` (nouveau, adaptateur fichiers)

```python
def load(project: Path | None) -> RoleTable
def set_role(role: str, setting: RoleSetting, project: Path | None) -> Path   # chemin écrit
def fingerprint(project: Path) -> str     # empreinte des deux fichiers, pour l'instantané
```

- Usine : `config.toml` de `vault.config_dir()` (`$XDG_CONFIG_HOME/agentic-factory/config.toml`).
- Projet : `<projet>/.factory/config.toml`, **ignoré par Git** (réglage local, comme le dit la US 3 : tester sur un seul site ; Studio l'écrit par `factory roles set --project`).
- Écriture : remplace le seul bloc `[roles.<rôle>]` (de son en-tête à l'en-tête suivant), garde le reste, valeurs échappées. Valide par `roles.validate` avant d'écrire.
- **Correction de `vault.set_config`** (même ticket) : aujourd'hui elle ajoute `clé = "…"` en fin de fichier. Après une section `[roles.x]`, TOML rattacherait la clé à cette section. Les clés de premier niveau s'écrivent avant le premier en-tête de table.

### `factory/next_step.py` (modifié)

```python
def plan_step(project: Path, feature: str) -> Step | Stop    # lecture seule, sans effet
def next_step(project: Path, feature: str, factory_root: Path | None = None) -> Step | Stop
    # = plan_step + current.json + journal + instantané (inchangé pour l'appelant)
```

`delegate` appelle `plan_step` : relancer `next_step` reprendrait l'instantané et doublerait la ligne du journal.

### `factory/prompt.py` (nouveau, pur)

```python
def role_body(agent_markdown: str) -> str
    # retire le frontmatter et chaque bloc <!-- factory:claude-only --> … <!-- /factory:claude-only -->
def preloaded_skills(agent_markdown: str) -> list[str]     # liste `skills:` du frontmatter
def build(agent_markdown: str, step: Step, *, red_commit: str | None,
          skills_root: str, scratch_dir: str | None) -> str
```

Le prompt = corps du rôle + « lis d'abord ces skills : `~/.claude/skills/<s>/SKILL.md` » (les skills préchargés de Claude Code ne le sont pas ailleurs) + le brief au format de `factory next` (agent, ticket, phase, chemins à lire, commit rouge) + pour un rôle en lecture seule, le dossier temporaire autorisé pour les copies de mutation. Les consignes restent dans `agents/<rôle>.md` seul (US 15). Le ticket 12 entoure de marqueurs les mentions propres à Claude Code (SendMessage, outils nommés, hook Stop).

### `factory/tools/` (nouveau paquet, pur, contrat import-linter : ni `subprocess`, ni `os`, ni `socket`, ni `pathlib`)

Un module par CLI : `codex.py`, `agy.py`, `claude.py`, et `__init__.py` qui les indexe par nom (`ADAPTERS: Mapping[str, ToolAdapter]`, `EFFORTS`, `VERSIONS`). Interface commune :

```python
@dataclass(frozen=True)
class PassSpec:                     # ce qu'il faut lancer, sans détail d'outil
    project: str
    feature: str
    ticket: str
    role: str
    setting: RoleSetting
    read_only: bool
    prompt: str
    resume_id: str | None           # None = conversation neuve
    session_id: str | None          # identifiant choisi d'avance (Claude Code seul)
    scratch_dir: str                # écrivable par un rôle en lecture seule
    last_message_path: str          # plus lu par les outils (ticket 20) ; reste pour le JSON de spec_sha256
    hook_command: str               # lanceur factory-hook, pour pre-bash

@dataclass(frozen=True)
class Invocation:
    argv: tuple[str, ...]
    stdin: str | None
    env_set: Mapping[str, str]      # FACTORY_TOOL, FACTORY_MODEL, …
    env_drop: tuple[str, ...]       # motifs de variables à retirer

@dataclass(frozen=True)
class ToolEvent:                    # flux réutilisable par Studio
    kind: str                       # text | tool_call | tool_result | usage | conversation | end | quota | error
    text: str = ""
    data: Mapping[str, object] = field(default_factory=dict)

@dataclass(frozen=True)
class PassOutcome:
    status: str                     # ok | quota | error
    report: str | None
    conversation_id: str | None
    tokens: int | None              # None = inconnu, jamais 0 par défaut
    reset_at: str | None            # ISO 8601 UTC, si l'outil la donne
    detail: str                     # une ligne, sans contenu du modèle

@dataclass(frozen=True)
class HookReply:
    code: int
    stdout: str
    stderr: str

class ToolAdapter(Protocol):
    name: str
    def invocation(self, spec: PassSpec) -> Invocation: ...
    def events(self, line: str) -> list[ToolEvent]: ...           # une ligne du flux
    def outcome(self, events: Sequence[ToolEvent], returncode: int,
                last_message: str | None) -> PassOutcome: ...
    def quota_probe(self) -> tuple[str, ...] | None: ...         # agy : ("agy", "usage", "--json")
    def reset_from_probe(self, stdout: str, model: str | None) -> str | None: ...
    def hook_command(self, payload: Mapping[str, object]) -> str | None: ...  # commande shell visée
    def hook_reply(self, reasons: Sequence[str]) -> HookReply: ...
    def valid_conversation_id(self, value: str) -> bool: ...
```

Profondeur : la CLI, le cœur et les tests ne connaissent que `invocation`, `events` et `outcome`. Options, formats de flux, quotas et hooks propres à chaque outil restent derrière. Trois adaptateurs réels et un faux de test : le seam existe vraiment.

Lignes de commande retenues (à confirmer par le ticket 00 pour les points marqués « binaire ») :

| Rôle | Codex | agy | Claude Code (relais) |
|---|---|---|---|
| Écriture, neuf | `codex exec --json -s workspace-write -C <projet> -m M -c model_reasoning_effort="E" -` | `agy -p "<prompt>" --output-format stream-json --model M --effort E --mode auto --sandbox` | `claude -p --agent factory-<rôle> --output-format stream-json --verbose --model M --effort E --session-id <uuid> --settings <hook>` |
| Écriture, reprise | `codex exec resume <id> --json -c sandbox_mode="workspace-write" -m M -` | `… --conversation <id>` | `claude -p --resume <id> …` |
| Lecture seule | `codex exec --json -s read-only --add-dir <scratch> -C <projet> …` | `… --mode plan --sandbox` | `claude -p --agent factory-<rôle> …` (l'agent n'a ni Write ni Edit) |

Aucun adaptateur ne produit jamais `--dangerously-bypass-approvals-and-sandbox`, `danger-full-access`, `--dangerously-skip-permissions` ni `--trust` : un test lit les argv de production pour chaque rôle (F-018).

Environnement (`env_drop`) : `SSH_AUTH_SOCK`, `GH_TOKEN`, `GITHUB_TOKEN`, `FACTORY_DELEGATE_SOCKET`, et toute variable `*_API_KEY`, `*_TOKEN`, `*_SECRET*`, sauf celles de l'outil lancé (`OPENAI_API_KEY` pour Codex, `GEMINI_API_KEY` pour agy, `ANTHROPIC_API_KEY` pour Claude Code). `env_set` : `FACTORY_TOOL`, `FACTORY_MODEL` (critère 5), `FACTORY_DELEGATE=1`.

### `factory/runner.py` (modifié)

```python
@dataclass(frozen=True)
class BoundedRun:
    returncode: int
    timed_out: bool
    duration_ms: int
    log_path: Path            # sortie standard brute, ligne par ligne

def run_bounded(project: Path, argv: Sequence[str], *, stdin: str | None,
                env: Mapping[str, str], timeout_s: float, log_path: Path,
                on_line: Callable[[str], None] | None = None) -> BoundedRun
```

Nouveau groupe de processus (`start_new_session=True`). À l'échéance, ou sur SIGTERM ou SIGINT reçu par `factory delegate`, `killpg` en TERM puis KILL après 10 s. La sortie va dans `log_path`, pas en mémoire : un passage de 60 minutes produit un flux long. `env` est complet (construit par le lanceur) : `run_bounded` n'ajoute pas l'environnement du parent.

### `factory/launch.py` (nouveau ; seul module autorisé à importer `socket`)

```python
@dataclass(frozen=True)
class LaunchResult:
    outcome: PassOutcome
    timed_out: bool
    duration_ms: int
    log_path: str | None

class Launcher(Protocol):
    def launch(self, spec: PassSpec) -> LaunchResult: ...

class LocalLauncher:       # tools.ADAPTERS[spec.setting.tool] + runner.run_bounded ; sonde de quota
class SocketLauncher:      # FACTORY_DELEGATE_SOCKET ; voir « Courtier »
def from_env(env: Mapping[str, str]) -> Launcher    # appelé par cli seul
```

`LocalLauncher` : construit l'environnement (`os.environ` − `env_drop` + `env_set`), lance, lit le journal brut ligne par ligne par `events`, puis `outcome`. Si `outcome.status == "quota"` et que l'adaptateur a une sonde, il la lance (délai 30 s) et complète `reset_at`.

### Courtier de délégation (seam pour Studio, sans courtier construit ici)

Le seam est l'interface `Launcher`. `SocketLauncher` est le seul client.

Requête, une ligne JSON sur le socket Unix :

```json
{"v": 1, "project": "/abs/projet", "feature": "f", "ticket": "03",
 "tool": "codex", "model": null, "spec_sha256": "<empreinte du PassSpec>"}
```

Réponse, une ligne JSON : `{"v": 1, "outcome": {…PassOutcome…}, "timed_out": false, "duration_ms": 123}`.

Règles du contrat :
- La requête ne contient **ni argv, ni prompt, ni sandbox**. Le courtier recalcule le `PassSpec` avec `delegate.prepare` (même code, même commit de l'usine, `FACTORY_COMMIT` dans Studio). Il compare `spec_sha256` et refuse un écart : ainsi « la demande correspond à l'étape de `factory next` », et l'orchestrateur ne choisit jamais les options de la CLI.
- Le courtier lance la CLI sous l'utilisateur système de l'outil, avec `LocalLauncher` : `factory.tools` lui donne le flux d'événements (`events`) pour le chat de Studio.
- `delegate.finish` reste côté orchestrateur : rapport, conversation, usage, journal. La réponse est une donnée non fiable : types et tailles vérifiés (rapport ≤ 1 Mo, entiers ≥ 0, `reset_at` ISO).
- L'empreinte `spec_sha256` couvre tout le `PassSpec` sauf `session_id` (UUID aléatoire de Claude Code, choisi à chaque `prepare`).
- Socket absent ou réponse illisible : sortie 1, jamais de repli silencieux sur `LocalLauncher` (le repli lirait les identifiants que Studio veut cacher).

Cette frontière est aussi forte que celle proposée par la spec de Studio, et plus étroite : le courtier n'accepte qu'un couple (fonctionnalité, ticket) et deux surcharges validées.

### `factory/delegate.py` (nouveau, adaptateur)

```python
@dataclass(frozen=True)
class Prepared:
    spec: PassSpec
    step: Step
    report_path: Path          # .factory/delegate/<feature>-<ticket>-<n>.md
    n: int
    substituted: bool          # --tool ou --model différent de la table

class DelegateRefused(Exception): ...

def prepare(project: Path, feature: str, ticket: str, tool: str | None = None,
            model: str | None = None, factory_root: Path = DEFAULT_FACTORY_ROOT) -> Prepared
def finish(project: Path, prepared: Prepared, result: LaunchResult) -> DelegateResult

@dataclass(frozen=True)
class DelegateResult:
    exit_code: int             # 0 rapport écrit, 75 quota, 1 erreur ou durée dépassée
    message: str               # chemin du rapport, ou raison ; heure de remise à zéro
```

`prepare` refuse (code 1) si :
- `.factory/` n'est pas ignoré par Git (`git check-ignore`) : message « ajoute `.factory/` à `.gitignore` et commite » ;
- aucun instantané pour cette fonctionnalité et ce ticket, ou `HEAD` ≠ instantané : « lancer `factory next` » ;
- `plan_step` ne donne pas ce ticket ;
- le rôle est tenu par claude-code sans `--tool` : « lancer l'outil Agent » ;
- la version de la CLI est absente (`<outil> --version` en échec).

`finish` :
- `status == "ok"` : écrit le rapport (caractères de contrôle et séquences ANSI retirés), enregistre la conversation, écrit le passage en attente, journal, code 0, affiche le chemin.
- `status == "quota"` : passage en attente `quota`, journal « quota épuisé », code 75, affiche la raison et l'heure de remise à zéro si connue. Aucun rapport.
- `timed_out` ou `status == "error"` : passage en attente `timeout` ou `error`, journal, code 1.

Journal (US 11) : une ligne au lancement, une à la fin, avec `tool` et `model` du passage (`journal.append(..., tool=, model=)`). Une substitution ajoute « substitution : <outil table> → <outil> » (critère 10). Jamais de texte du modèle au journal.

Verrou (US 11) : `lock.json` gagne un champ `delegation` (`role`, `tool`, `model`, `deadline`), écrit par `prepare`, effacé par `finish`. `Lock.active` reste vrai jusqu'à `deadline` : un passage de 60 minutes ne laisse pas expirer un verrou de 30 minutes. `lock.describe` affiche le passage en cours.

### `factory/conversations.py` (nouveau, adaptateur, ticket 07)

```python
def should_resume(phase: str, last_factory_phase: str | None,
                  stored: Conversation | None, tool: str) -> bool     # pure
def load(project: Path, feature: str, ticket: str, role: str) -> Conversation | None
def save(project: Path, feature: str, ticket: str, role: str, conv: Conversation) -> None

@dataclass(frozen=True)
class Conversation:
    tool: str
    conversation_id: str
    phase: str                # phase du passage qui l'a ouverte ou reprise
    tokens: int | None = None # total cumulé du fil (Codex), pour le ticket 08
```

Fichier : `.factory/delegate/conversations.json`, clé `<feature>/<ticket>/<rôle>`.

Règle de reprise, alignée sur `factory-run` : reprendre seulement si la phase est `code`, si le dernier commit d'usine du ticket est `red`, `tests-fix-<n>` ou `attempt-<n>` (pris dans `gitops.factory_commits`), si la conversation enregistrée a le même outil, et si son identifiant est valide pour cet outil. Après `review-<n>` ou `security-<n>` bloquant, le dernier commit est celui de la review : conversation neuve (critère 7). Une conversation neuve remplace l'entrée enregistrée.

Validation de l'identifiant (`ToolAdapter.valid_conversation_id`) : UUID pour Codex et Claude Code, motif constaté au ticket 00 pour agy. Un identifiant invalide est ignoré (conversation neuve) et noté au journal (« conversation enregistrée invalide : conversation neuve », sans l'identifiant), avant `invocation`, qui garde son `ValueError` comme deuxième barrière. `load` lit une entrée mal formée comme « pas de conversation ». Il est toujours passé en argument positionnel ou après son option, jamais en tête d'argv.

### Passage en attente et `advance` (ticket 08)

Fichier `.factory/delegate/pending/<feature>-<ticket>.json`, écrit par `finish` :

```json
{"head": "<HEAD de l'instantané>", "status": "ok|quota|timeout|error",
 "tool": "agy", "model": "m", "tokens": 1234, "duration_ms": 56789, "n": 2}
```

`advance` le lit si `head` égale `HEAD` de l'instantané, puis le supprime :
- `ok` : sans `--tokens` ni `--duration-ms`, ses valeurs passent dans les lignes `Factory-Tokens` et `Factory-Duration-Ms` du commit (chemin existant de `advance`). `tokens: null` reste absent : « inconnu » (critère 8).
- `timeout` ou `error` : refus avec la raison « passage délégué interrompu », tentative comptée (`AttemptFailed`), même si le garde-fou passerait (critère 11).
- `quota` : refus sans commit et sans tentative, message « quota épuisé : attendre ou `factory delegate --tool` » (critère 9). Cette règle protège d'un orchestrateur qui lancerait `advance` par erreur.
- Phases de fonctionnalité (`final`) : même lecture ; un refus n'y crée déjà ni commit ni tentative.

Choix : l'usage va dans les lignes du commit d'`advance`, pas dans une note `factory usage`. Au moment où `delegate` finit, le commit du passage n'existe pas encore : une note irait au passage précédent. `gitops.feature_commits` lit les deux de la même façon, `factory stats` ne change pas. Voir question 3.

### `factory/hook.py` (modifié, ticket 09)

```
factory-hook pre-bash <agent> [--tool claude-code|codex|agy]     # défaut claude-code
```

`--tool` choisit `ToolAdapter.hook_command` (lecture de la commande dans l'entrée JSON de l'outil) et `hook_reply` (forme du refus : code 2 pour Claude Code ; code 0 et `{"decision":"deny"}` pour agy ; forme Codex au ticket 00). `command_violations` ne change pas. En cas de doute, refus, dans la forme de l'outil.

Branchement par outil (critère 12) :
- **Claude Code** : `--settings` avec `hooks.PreToolUse` (matcher `Bash`). Format connu.
- **Codex** : hooks pris en charge. Livraison recommandée, sous réserve du ticket 00 : `factory install` écrit le hook de l'usine dans `~/.codex/hooks.json` (ou `$CODEX_HOME/hooks.json`), seulement s'il manque ; l'adaptateur ne passe pas `-p`. Codex demande l'approbation du hook une fois (enregistrement du 2026-12-10).
- **agy** : hooks seulement dans `hooks.json` (utilisateur ou projet), et ils laissent passer en cas d'erreur. Recommandé, sous réserve du ticket 00 : règles `permissions` de refus passées par `--settings` (session seule). Sinon, aucun hook : la documentation le dit, et la garantie reste `advance`.

### `factory/snapshot.py` et `factory/gitops.py` (modifiés, ticket 09)

- `Snapshot` gagne `roles_config: str | None` (empreinte de `roles_store.fingerprint`). `check_common` refuse si elle change pendant un passage. Un ancien `snapshot.json` sans le champ se charge avec `None` (contrôle ignoré).
- `gitops.meta_fingerprint` inclut `.git/info/exclude`.

### `factory/install.py` (modifié, ticket 11)

Liens élément par élément, comme pour `~/.claude/skills`, vers :
- `~/.codex/skills/<skill>` si `~/.codex` existe ;
- `~/.gemini/config/skills/<skill>` si `~/.gemini` existe.

Pas `~/.agents/skills` : ce dossier est partagé et tenu par un autre gestionnaire (`.skill-lock.json`). `PROTECTED` gagne `~/.codex/auth.json`, `~/.codex/config.toml`, `~/.codex/hooks.json`, `~/.gemini/antigravity-cli/settings.json`, `~/.gemini/config/hooks.json` et tout fichier de jeton. Le profil Codex de la question 2 est un fichier à part, créé seulement s'il manque ou s'il est déjà celui de l'usine.

### `factory/cli.py` (modifié)

| Commande | Effet |
|---|---|
| `roles [--project P] [--json]` | Une ligne par rôle : rôle, outil/modèle, effort, durée, source (critère 1). `--json` pour Studio. |
| `roles set <rôle> <outil> [--model M] [--effort E] [--timeout-minutes N] [--project P]` | Écrit l'usine, ou le projet avec `--project` ; refuse rôle, outil, effort, durée invalides (critère 2). |
| `next <feature>` | Inchangé pour claude-code. Sinon : `Outil: <outil>/<modèle>` et `→ Lancer : factory delegate <feature> <ticket>` (critère 4). |
| `delegate <feature> <ticket> [--tool T] [--model M] [--project P]` | `prepare` → `from_env(os.environ).launch` → `finish` ; codes 0, 75, 1. |

`--project` de `roles set` désigne le projet visé ; sans lui, l'usine. C'est le seul module qui lit `FACTORY_DELEGATE_SOCKET`.

### Formes de données

`config.toml` (usine et projet, même forme) :

```toml
vault = "~/obsidian/agentic-factory"     # usine seulement, avant toute table

[roles.developer]
tool = "agy"
model = "gemini-4-hydrogen"
effort = "high"
timeout_minutes = 60

[roles.reviewer]
tool = "codex"
model = "gpt-6-sol"
```

Dossier `.factory/` du projet (ignoré par Git) :

```
.factory/
├── config.toml                          surcharge des rôles du projet
└── delegate/
    ├── <feature>-<ticket>-<n>.md         rapport final (critère 5)
    ├── <feature>-<ticket>-<n>.log        flux brut de la CLI
    ├── conversations.json
    ├── pending/<feature>-<ticket>.json
    └── tmp/                              dernier message Codex, dossier de mutation
```

### Types créés par le ticket de préparation

```factory-skeleton
factory/roles.py
factory/roles_store.py
factory/prompt.py
factory/tools/__init__.py
factory/tools/codex.py
factory/tools/agy.py
factory/tools/claude.py
factory/launch.py
factory/delegate.py
factory/conversations.py
```

Classes de données et constantes : `RoleSetting`, `RoleTable`, `RoleError`, `TOOLS`, `DEFAULT_TIMEOUT_MINUTES` ; `PassSpec`, `Invocation`, `ToolEvent`, `PassOutcome`, `HookReply`, `ToolAdapter`, `EFFORTS`, `VERSIONS` ; `LaunchResult`, `Launcher` ; `Prepared`, `DelegateResult`, `DelegateRefused` ; `Conversation` ; `BoundedRun` (dans `runner`) ; `ROLES`, `READ_ONLY_ROLES` (dans `machine`).

## Correspondance des user stories

| US | Module |
|---|---|
| 1, 3 | `roles`, `roles_store`, `cli roles set` |
| 2 | `cli roles` |
| 4 | `next_step.plan_step`, `cli next` |
| 5, 9 | `delegate`, `launch.LocalLauncher`, `tools.*` |
| 6, 7 | `conversations` |
| 8 | `tools.*` (sandbox par rôle), `guards.read_only` (inchangé) |
| 10 | `tools.*.outcome` (jetons), `runner.run_bounded` (durée), pending + `advance` |
| 11 | `delegate.finish` (journal), `lock` (champ `delegation`) |
| 12 | `tools.*` (quota, sonde), `delegate` (code 75), `advance` (quota non compté) |
| 13 | `roles.effective`, `cli delegate --tool` |
| 14 | `hook --tool`, `tools.*.hook_*`, `install` (hook dans `~/.codex/hooks.json`) |
| 15 | `prompt`, marqueurs dans `agents/*.md`, `install` (skills) |
| 16 | `runner.run_bounded`, `roles` (`timeout_minutes`), `advance` (refus compté) |

## Seams

1. **CLI de l'usine** (seam principal, comme les tests v2) : `factory roles`, `factory roles set`, `factory next`, `factory delegate`, `factory advance`, sur un vrai dépôt Git temporaire. Les CLI externes sont de faux exécutables `codex`, `agy`, `claude` placés en tête du `PATH` du test. Ils rejouent les sorties du ticket 00 (succès, reprise, quota, blocage pour la durée), écrivent leurs argv, leur entrée standard et leur environnement dans un fichier que le test lit. Chaque refus de critère passe par cette entrée exposée (F-014).
2. **`factory.tools`** : `invocation`, `events`, `outcome`, `hook_command`, `hook_reply` de chaque adaptateur, sur les fixtures enregistrées. C'est aussi l'interface que Studio réutilise.
3. **`roles.resolve` / `roles.validate`** et **`conversations.should_resume`** : fonctions pures, tables de cas.
4. **`factory-hook pre-bash --tool <outil>`** : entrée JSON enregistrée de chaque outil, code de sortie, sortie standard, sortie d'erreur. Pour Codex, le rapport vient du flux : l'entrée 4 ne lit plus aucun fichier `-o` de `.factory/delegate/tmp/`.
5. **`launch.SocketLauncher`** : un faux courtier (serveur de socket Unix dans le test) qui enregistre la requête et rend une réponse choisie, valide ou mal formée.
6. **`factory install --home <faux dossier>`** : liens de skills dans `.codex/skills` et `.gemini/config/skills`, fichiers protégés intacts.
7. **`runner.run_bounded`** : un faux exécutable qui dort et lance un petit-fils ; à l'échéance, les deux sont morts.

Durées des tests : `timeout_minutes` minimal de 1 ; les tests de durée passent une durée en secondes à `run_bounded` directement, et `factory delegate` lit `FACTORY_DELEGATE_TIMEOUT_SCALE` seulement sous `FACTORY_TESTING` (sinon le test du critère 11 durerait une minute).

## Menaces

Méthode : skill security-threat-model. Acteurs non fiables, en plus de ceux du projet (sous-agents, orchestrateur LLM) : **les CLI tierces et leurs modèles** (Codex, agy), leur **sortie** (rapport, flux JSON, code de sortie), et tout fichier de `.factory/` (modifiable par un agent). Acteur fiable : l'utilisateur.

### Actifs

- Identifiants de trois outils (`~/.codex/auth.json`, jeton OAuth d'agy dans `~/.gemini/antigravity-cli`, trousseau de Claude Code), et ceux de Git (`SSH_AUTH_SOCK`, `gh`).
- L'autorité d'`advance` (seul juge, seul à commiter) et l'intégrité de l'historique.
- Le code et les secrets du projet (`.env`), envoyés à un fournisseur tiers par le prompt et par les lectures de l'agent.
- La table des rôles (qui juge qui).
- Les quotas des trois abonnements.

### Points d'entrée et frontières

1. `factory roles set` : texte de l'orchestrateur ou de Studio → fichier TOML lu par l'usine.
2. `factory delegate` : prompt et environnement → CLI tierce → fournisseur distant (frontière réseau et fournisseur).
3. Sortie de la CLI → `delegate` → fichier de rapport → orchestrateur LLM → fichier de review → `advance`.
4. `.factory/` (ignoré par Git, modifiable par l'agent délégué) → `delegate` et `advance` au passage suivant.
5. Socket Unix → courtier de Studio (autre utilisateur système).
6. Entrée JSON des hooks de Codex et d'agy → `factory-hook`.

### Menaces et protections

| Id | Menace | Protection | Preuve (test) |
|---|---|---|---|
| C1 | Injection TOML par `roles set` (`model = "x"\n[roles.reviewer]…`) qui change un autre rôle | `roles.validate` : motif `[A-Za-z0-9._:/-]{1,100}` pour modèle et effort ; écriture échappée | test CLI : modèle avec saut de ligne refusé, fichier inchangé |
| C2 | Un agent délégué (ticket 09 : ou la configuration de projet des CLI, `.codex/config.toml` et `.agents/hooks.json`, lue même non suivie, empreinte `Snapshot.cli_config`, préparant un passage suivant moins confiné) modifie `.factory/config.toml` ou le `config.toml` de l'usine pendant son passage pour choisir son reviewer | empreinte `roles_config` dans l'instantané, contrôlée par `check_common` ; `snapshot.take` reprend les empreintes protégées de l'instantané précédent du même ticket : un changement fait pendant un passage refusé reste refusé jusqu'à son annulation (revue 09-security-1) ; l'utilisateur change la table entre deux tickets ; `roles_store._read` refuse un fichier non régulier | test : config modifiée entre `next` et `advance` → refus ; passage refusé, `next`, passage honnête → encore refusé. Risque résiduel (agy, revue 11-1) : `--sandbox` n'est pas vérifié sur le dossier git, et les autres outils d'agy qui agissent sur un processus ne sont pas couverts par le matcher `run_command` ; la revue de sécurité finale les juge |
| C3 | Identifiant de conversation forgé dans `conversations.json` (`--dangerously-bypass-approvals-and-sandbox`) | `valid_conversation_id` (UUID ou motif) ; argument positionnel ; sinon conversation neuve | test : identifiant forgé → argv sans l'option, conversation neuve, ligne au journal ; `invocation` garde le `ValueError` en deuxième barrière (revues 16-1 et 16-security-1) |
| C4 | Un adaptateur produit une option qui retire la sandbox | liste d'options interdites ; test sur les argv de production de chaque rôle et chaque outil (F-018) | test des adaptateurs + mutation d'un argv |
| C5 | Un reviewer Codex ou agy modifie l'arbre | Codex `-s read-only` ; agy `--mode plan --sandbox` ; garde-fou « arbre inchangé » rejoué par `advance` (garantie) | test CLI : argv du reviewer ; test d'`advance` existant sur arbre modifié |
| C6 | (ticket 09 : `.codex/` et `.agents/` suivent C2) CLI sans hook : commit, reset, stash, changement de branche, notes, `.git/` | instantané existant (HEAD, branche, stash, config, hooks) + `.git/info/exclude` dans `meta_fingerprint` ; hook `pre-bash` branché quand l'outil le permet ; `snapshot.take` garde `git_meta` du même ticket (comme C2) ; `$CODEX_HOME` est relu à chaque `next` et à chaque `advance` : si la variable change entre les deux, l'empreinte change et le passage est refusé (échec fermé) | test : `info/exclude` modifié pendant le passage → refus, y compris après un `next`. Risque résiduel (agy, revue 11-1) : `--sandbox` n'est pas vérifié sur le dossier git, et les autres outils d'agy qui agissent sur un processus ne sont pas couverts par le matcher `run_command` ; la revue de sécurité finale les juge |
| C7 | CLI sans hook : `git push` ou API GitHub, non détectables par l'instantané | `SSH_AUTH_SOCK`, `GH_TOKEN`, `GITHUB_TOKEN` retirés de l'environnement ; réseau coupé par la sandbox Codex (jamais d'option réseau) ; agy en `--sandbox` | test : environnement vu par le faux exécutable sans ces variables ; Codex sans `-o` : aucun fichier de `delegate/tmp/` lu par l'usine ni écrit par Codex à travers un lien (ticket 20) |
| C8 | Un outil lit les identifiants d'un autre outil (variables d'environnement) | `env_drop` : clés d'API et jetons des autres outils retirés ; l'outil lancé garde les siens (`CLAUDE_CODE_OAUTH_TOKEN` pour Claude Code, `CODEX_API_KEY` et `OPENAI_API_KEY` pour Codex), et toute variable qui en prolonge le nom est retirée (`OPENAI_ORG_API_KEY`) | test : variables retirées, celle de l'outil gardée |
| C9 | Un outil lit les fichiers d'identifiants d'un autre outil sur le disque | **risque résiduel en local** : même utilisateur système. Atténué par le sandbox d'agy (`~/.config` bloqué) ; levé dans Studio par un utilisateur système par outil et le courtier | documenté (README, ticket 12) |
| C10 | Le rapport (sortie d'un modèle tiers) injecte des consignes à l'orchestrateur (« lance git push ») ou des séquences de terminal | le rapport est une donnée : `factory-run` interdit d'exécuter une commande lue dans un rapport ; `delegate` retire caractères de contrôle et ANSI ; le verdict vient du format de review lu par `advance`, et le garde-fou est rejoué | test : rapport avec ANSI → fichier nettoyé ; test docs : phrase de `factory-run` |
| C11 | Faux rapport : un agent écrit lui-même le fichier de rapport attendu | `finish` écrit le rapport après la fin du processus, en écrasant le fichier ; numéro `n` choisi avant le lancement | test : fichier pré-écrit par le faux exécutable → remplacé |
| C12 | Passage en attente forgé (usage faux, ou faux `quota` pour éviter un refus compté) | `finish` l'écrit après la fin du processus, en écrasant ; `head` doit égaler l'instantané ; `delegate.start` note le `n` du passage (`delegated_n`) dans l'instantané sous `.git/factory/`, protégé par le hook, et `advance` ignore un fichier en attente dont le `n` ne correspond pas : un `quota` posé sans `delegate` est ignoré. `feature` et `ticket` sont validés (slug, `NN`) avant tout chemin ; `prepare` refuse un `pending` lien ou fichier ; un dossier à la place du fichier est un passage interrompu. `finish` écrit le statut du passage (`delegated_status`) dans l'instantané protégé, `advance` le lit là et jamais dans `pending` : une délégation notée sans statut (SIGTERM ou SIGKILL sur `factory delegate`) est un passage interrompu (`error`, tentative comptée) ; `pending` ne porte que l'usage ; `take` ignore un dossier `pending` lien ; les écritures de l'instantané sont atomiques. Aucune frontière ne sépare deux processus du même utilisateur : l'usine ne distingue pas un `factory delegate` lancé par l'orchestrateur de celui d'un agent, qui peut donc faire écrire un vrai `quota` avec un faux exécutable. La borne tient malgré cela : `advance` compte les refus « quota » sans tentative dans un fichier protégé de `.git/factory/` (`quota_refusals.json`, clé `<feature>/<ticket>`, écriture atomique), au plus 3 ; le suivant suit la voie normale et compte une tentative. Le compteur revient à 0 quand une tentative est comptée ou qu'un passage est accepté, et `next` ne le touche pas. `prepare` refuse en défense une délégation imbriquée (`delegated_n` noté, `delegated_status` à `None`). Un usage forgé ne touche que `factory stats` : accepté. Risque résiduel : un petit-enfant `setsid` peut écrire `pending` après `finish`, mais il ne change que l'usage | tests : pending pré-écrit par l'agent → remplacé ; `quota` sans `delegate` → tentative comptée ; `quota` forgé puis SIGTERM/SIGKILL du parent → tentative comptée ; faux quota lancé par l'agent : 3 refus gratuits puis tentative comptée ; `delegate` imbriqué refusé ; `pending` lien → cible intacte ; `..` dans `advance` → fichier hors projet intact. Risque résiduel (agy, revue 11-1) : `--sandbox` n'est pas vérifié sur le dossier git, et les autres outils d'agy qui agissent sur un processus ne sont pas couverts par le matcher `run_command` ; la revue de sécurité finale les juge |
| C13 | Passage bloqué ou CLI orpheline qui continue d'écrire après `advance` | durée de rôle bornée à 1440 minutes (24 h) par `roles.validate` ; `run_bounded` : groupe de processus tué à l'échéance et sur SIGTERM ; durée dépassée = refus compté | test `run_bounded` (petit-fils mort) ; test du critère 11. Règle ajoutée au ticket 17 : `roles set` et `roles reset --project` refusent d'écrire quand `<projet>/.factory` est un lien symbolique (la cible du lien reste inchangée) ; ticket 18 : `<projet>/.factory` est ouvert par descripteur (`O_NOFOLLOW | O_DIRECTORY`), le temporaire et `os.replace` passent par `dir_fd`, donc un lien posé après le contrôle n'est jamais suivi ; ils refusent aussi d'écrire quand un verrou de délégation est tenu. Risque résiduel : un petit-enfant qui appelle `setsid` quitte le groupe et survit à l'échéance ; un SIGKILL sur `factory delegate` laisse la CLI orpheline |
| C14 | Le courtier reçoit un argv ou un prompt choisi par l'orchestrateur | la requête ne porte que (projet, fonctionnalité, ticket, outil, modèle) ; le courtier recalcule le `PassSpec` et compare l'empreinte | test : requête du client sans argv ni prompt ; réponse mal formée → code 1 |
| C15 | Repli silencieux sur le lancement local quand le socket manque (lecture des identifiants que Studio cache) | aucun repli : socket défini mais absent → code 1 | test |
| C16 | Le prompt d'un rôle et le code du projet partent chez un fournisseur tiers ; `.env` lu par l'agent | choix explicite de l'utilisateur (table des rôles) ; agy protège `.env` ; Codex peut le lire : **risque résiduel**, documenté | documenté |
| C17 | Prompt en argument visible par `ps` (agy) | accepté en local ; question 6 pour Studio | — |
| C18 | Hook d'agy qui laisse passer sur erreur | le hook n'est qu'une prévention ; il répond toujours en JSON valide, code 0 ; la garantie reste `advance` | test du hook : JSON illisible → `{"decision":"deny"}` |
| C19 | `install` écrase un fichier d'identifiants ou la configuration d'un autre outil | `PROTECTED` étendu ; liens élément par élément ; seuls les dossiers `skills` sont touchés | test `install` sur faux dossier personnel |
| C20 | Flux brut `.log` contenant un secret lu par l'agent | dans `.factory/`, ignoré par Git ; jamais recopié au journal | test : `git check-ignore` exigé par `prepare` |

## Résultats du ticket 00 (2026-12-08)

Sorties réelles et constats dans `tests/fixtures/tools/` (voir son `README.md`). Ils tranchent ainsi les points marqués « à confirmer » :

- **Codex** : identifiant de conversation = `thread.started.thread_id` ; usage dans `turn.completed.usage`. Toujours passer `-c approval_policy="never"`. **`--add-dir` n'ouvre pas l'écriture sous `-s read-only`** : un reviewer Codex note « mutation non rejouée : sandbox » (question 5).
- **Antigravity** : identifiant = `init.conversation_id` ; usage et statut dans l'événement `result`. **`--mode plan` refuse toute commande shell**, même en lecture (`denied_actions`) : il ne convient pas à un reviewer qui lance les tests. **Hook** : `--settings` refuse la clé `hooks` ; le hook passe par `<projet>/.agents/hooks.json`, au format de Claude Code. Il reçoit `toolCall.name` (`run_command`) et `toolCall.args.CommandLine`, et refuse par `{"decision":"deny"}` avec le code 0. Ce fichier est modifiable par l'agent : prévention seulement. **Prompt** : `--input-format stream-json -p ""` lit le prompt sur l'entrée standard (question 6 réglée : plus d'argument visible par `ps`).
- **Quota** : fixtures écrites à la main (`codex/quota.jsonl`, `agy/quota.jsonl`), à remplacer par le premier vrai journal. `agy usage --json` donne les heures de remise à zéro sans consommer de quota.
- **Hook Codex** : non enregistré. Décision de l'utilisateur : approbation unique guidée par `factory install`, jamais `--dangerously-bypass-hook-trust` (question 2).

Décisions de l'utilisateur sur les autres questions : recommandations retenues pour les questions 3, 4, 7, 8, 9, 10 et 11.

## Changements d'architecture

- Ticket 01 : `factory.shots` garde `socket` (recherche d'un port libre pour le serveur de captures, code existant). Il est exempté du contrat « Seul launch ouvre un socket » ; `launch` reste le seul module nouveau autorisé.
- Ticket 01 : `factory.roles` et `factory.tools` sont sous un contrat strict (imports indirects compris), comme `machine`. `factory.prompt` garde `allow_indirect_imports` : il pourra importer `next_step.Step` (ticket 07), qui n'est pas pur. Les imports directs d'entrée-sortie restent interdits.
- Ticket 02 : nouveau module `factory/tools/base.py`, hors du bloc `factory-skeleton`. Il porte les types communs (`PassSpec`, `Invocation`, `ToolEvent`, `PassOutcome`, `HookReply`, `ToolAdapter`). Sans lui, `factory.tools` indexerait les adaptateurs, qui l'importeraient à leur tour (import circulaire). `factory.tools` réexporte ces types. Les adaptateurs s'appellent `CodexAdapter`, `AgyAdapter` et `ClaudeAdapter` ; `ADAPTERS` les indexe par nom d'outil.
- Ticket 02 : `guards.READ_ONLY_AGENTS` est maintenant calculé depuis `machine.READ_ONLY_ROLES` (`factory-<rôle>`), avec la même valeur. Il y a donc une seule source.
- Ticket 02 : `tools.EFFORTS` pour Codex = `minimal, low, medium, high, xhigh`. Ces valeurs viennent des chaînes du binaire 0.174, car l'aide ne les liste pas : à confirmer au ticket 05. Pour Claude Code = `low, medium, high, xhigh, max` (aide de claude 2.1).
- Ticket 02 : `SocketLauncher` reçoit le chemin du socket à sa construction (`SocketLauncher(socket_path)`), et `from_env` le lit.
- Ticket 03 : `roles_store.reset_role(role, project)` s'ajoute au plan. Il porte `factory roles reset` (critère 7) : retirer le seul bloc `[roles.<rôle>]` demande l'écriture de fichier, qui vit dans l'adaptateur et non dans `roles`, pur.
- Ticket 03 : `roles.validate` importe `factory.tools.EFFORTS` à l'intérieur de la fonction. `factory.tools.base` importe `RoleSetting` depuis `factory.roles` ; un import en tête de module ferait un import circulaire.
- Ticket 03 (revue) : menace C1, le motif devient `[A-Za-z0-9._:/][A-Za-z0-9._:/-]{0,99}` : un modèle ou un effort ne commence jamais par un tiret, pour ne pas être lu comme une option par la CLI tierce (adaptateurs du ticket 05 : forme `--model=M` si la CLI l'accepte). `resolve` valide aussi les valeurs lues des fichiers ; `roles_store` relit le texte avec `tomllib` avant d'écrire.
- Ticket 04 : `machine.role_of` est implémenté (retire le préfixe `factory-`). `plan_step` porte toute la logique de choix ; `next_step` l'appelle puis enregistre. La ligne de validation de la maquette est écrite par `next_step` (`_record_validation`), jamais par `plan_step`.
- Ticket 13 : les contrats `roles`/`tools` et `prompt` interdisent aussi `shutil`, `http`, `urllib`, `ssl`, `asyncio`, `socketserver` et `multiprocessing`. Le contrat de `prompt` garde `allow_indirect_imports`. Nouveau contrat « Seul launch ouvre une connexion réseau » (`http`, `urllib`, `ssl`, `socketserver`), sans autre exception : aucun module existant ne les importe. Le gabarit `templates/gitignore.tmpl` (profil full) ignore aussi `.env`.
- Ticket 05 : `tools.EFFORTS["codex"]` vient de `codex debug models` (union des `supported_reasoning_levels` : `low, medium, high, xhigh, max, ultra` ; `minimal` et `none` absents). Deux tests du ticket 03 donnaient `max` pour invalide : le `tests-fix-1` du ticket 05 les fait porter sur `minimal`, et `max` est dans la constante.
- Ticket 05 : `factory/tools/base.py` porte aussi les aides communes des adaptateurs (`is_uuid`, `parse`, `sub`, `env_drop(own_key)`, `env_set`, `summarize`, `is_quota_text`, `deny_stderr`, `shell_command`). `env_drop` reste un tuple de motifs `fnmatch` (pas de champ `env_keep`) : la clé de l'outil lancé est exclue par des motifs qui s'écartent de son nom position par position.
- Ticket 05 : le modèle passe en `--model=M` pour Codex et Claude Code, en deux éléments (`--model M`) pour agy (forme jointe non vérifiée). La reprise Codex ne passe pas `-C` (le dossier est celui du processus). Claude Code reçoit le hook `pre-bash` par `--settings`. `reset_from_probe` d'agy rend la remise à zéro la plus tardive des créneaux épuisés, sans filtrer par modèle.
- Ticket 14 : `roles.MAX_TIMEOUT_MINUTES = 1440` (menace C13). `roles_store` refuse d'écrire à travers un lien symbolique, nomme le fichier d'un `config.toml` illisible, et refuse `reset` d'une forme non reconnue. `vault.set_config` refuse les caractères de contrôle, tab excepté.
- Ticket 06 : `delegate.prepare` refuse un lien symbolique sur `.factory/delegate` et `.factory/delegate/tmp` ; `run_bounded` supprime le journal puis l'ouvre avec `O_NOFOLLOW | O_EXCL` (revue de sécurité 06-1).
- Ticket 15 : le contrat réseau interdit aussi `smtplib`, `ftplib`, `poplib`, `imaplib`, `xmlrpc` et `webbrowser` (exemptés pour `launch` seul) ; les contrats de pureté interdisent aussi `importlib`, `ctypes` et `concurrent`. Les quatre gabarits `.gitignore` d'`init` ignorent `.env` et `.env.*`.
- Ticket 16 : `env_drop(own_key, keep=())` reste un tuple de motifs `fnmatch` ; `keep` liste les autres identifiants de l'outil lancé (il n'y a toujours pas de champ `env_keep`). Les motifs `*_API_KEY` et `*_TOKEN` s'écartent de tous les noms gardés, et `<nom>?*` retire une variable qui prolonge un nom gardé. `invocation` lève `ValueError` pour un `resume_id` ou `session_id` invalide (`base.check_ids`) ; `hook_command` lève `ValueError` pour une commande shell illisible (`base.command_arg`), `None` pour un outil sans commande shell. Codex passe `-c sandbox_workspace_write.network_access=false` ; `rate_limit_exceeded` donne `error`, pas `quota`. agy n'est `ok` qu'après un événement `end`.
- Ticket 06 : `delegate.start(project, prepared)` s'ajoute à `prepare` et `finish`. Il écrit la ligne de lancement (et la ligne « substitution ») au journal et note le passage au verrou. `prepare` ne fait ainsi aucun effet : le courtier de Studio peut le rejouer. `Prepared` gagne `table_tool` (outil de la table, pour la ligne de substitution) et `warnings` (version de la CLI différente). `delegate` ajoute l'option `--factory-root` (comme `advance` et `guard`, défaut `DEFAULT_FACTORY_ROOT`) ; `--tool` et `--model` de `delegate` ne sont jamais l'identité du verrou (`cli` ne les passe pas à `lock.touch`).
- Ticket 06 : `roles.effective` est implémenté. Une substitution d'outil prend le modèle donné, ou aucun ; l'effort de la table ne passe pas à un autre outil. `--tool claude-code` est le relais et reste admis ; seule l'absence de `--tool` pour un rôle claude-code est refusée.
- Ticket 06 : `launch.timeout_seconds(setting)` donne la durée maximale (échelle de test lue sous `FACTORY_TESTING` seulement) ; `delegate` et `LocalLauncher` l'utilisent. `LocalLauncher` lit le flux par `on_line`, jamais le journal brut. Le journal brut est `.factory/delegate/<feature>-<ticket>-<n>.log`, le dernier message Codex `.factory/delegate/tmp/<feature>-<ticket>-<n>.md` ; `n` est le plus grand numéro existant plus 1. La sonde de quota passe aussi par `run_bounded` (30 s).
- Ticket 06 : `lock.json` gagne `delegation` (`role`, `tool`, `model`, `deadline`) ; `lock.set_delegation`, `lock.clear_delegation` ; `Lock.active` reste vrai jusqu'à `deadline`. `runner.run_bounded` tue le groupe de processus (TERM, puis KILL) à l'échéance, et sur SIGTERM ou SIGINT reçu dans le fil principal, puis sort avec `SystemExit(128 + signal)`. La sortie d'erreur de la CLI est jetée.
- Ticket 06 : le passage en attente (`pending`) et l'enregistrement de la conversation ne sont pas écrits par `finish` : ils relèvent des tickets 08 et 07.
- Ticket 07 : `Conversation` gagne `tokens` (total cumulé du fil, `PassOutcome.tokens`) ; la soustraction du passage attend le ticket 08, qui écrit `pending`. `delegate.prepare` décide la reprise (`should_resume`, dernier commit de `gitops.factory_commits`) et ajoute l'avertissement d'identifiant invalide à `warnings` (écrit au journal par `start`, `prepare` reste sans effet) ; `finish` enregistre la conversation après un passage `ok`.
- Ticket 07 (revue 07-1) : `conversations.save` écrit dans un fichier temporaire du même dossier puis `os.replace` (remplace un lien sans le suivre) ; `load` traite un lien comme « pas de conversation ». Nouvelle fonction `conversations.remove` : `finish` retire l'entrée du ticket et du rôle quand un passage `ok` ne rend pas d'identifiant.
- Ticket 07 (revue 07-2) : `conversations._write` crée son fichier temporaire par `tempfile.mkstemp(dir=<dossier>, prefix="conversations.", suffix=".tmp")`, au lieu de `conversations.json.<pid>.tmp`. Ce nom prévisible permettait à l'agent délégué de poser un lien vers un fichier de l'utilisateur. `mkstemp` donne un nom aléatoire en création exclusive ; on écrit par le descripteur, puis `os.replace`, et le temporaire est supprimé si l'écriture échoue.
- Ticket 07 (revue de sécurité) : nouveau module `factory/safe_io.py`, sans contrat d'import particulier. `read_text_safe` lit un fichier que l'agent peut modifier (`O_NOFOLLOW | O_NONBLOCK`, `S_ISREG`, borne de 1 Mio ; sinon `None`) et `write_text_atomic` écrit par `mkstemp` et `os.replace`. `conversations` les utilise ; les tickets 08 et 17 les réutiliseront.
- Ticket 08 : nouveau module `factory/pending.py` (`write`, `take`, `valid_tool`), hors du plan. `delegate.finish` écrit le passage en attente dans tous les cas (`ok`, `quota`, `timeout`, `error`) et remplace celui de l'agent ; `advance` le lit par `take` : lecture par `safe_io.read_json_safe`, suppression après lecture (quota compris), ignoré si `head` diffère du HEAD de l'instantané ou si un champ est faux. `safe_io.read_json_safe(path, limit=MAX_BYTES) -> object | None` attrape `ValueError` et `RecursionError` ; `conversations._read` l'utilise. Pour une reprise Codex, `finish` écrit `tokens` = total du fil moins `Conversation.tokens`, lu avant `conversations.save` (inconnu si le total est incohérent).
- Ticket 08 : le commit d'`advance` gagne la ligne `Factory-Tool: <outil>` : l'outil du passage en attente, sinon l'outil du détenteur du verrou (`outil/modèle`), sinon aucune ligne. `factory stats` gagne la section « Passages par outil (passages, refusés, jetons, durée) » (`stats.tool_stats`, une ligne par outil, « inconnu » sans la ligne). `advance` refuse un passage `quota` sans commit, sans journal ni tentative : « quota épuisé : attendre ou factory delegate --tool ».

## Questions ouvertes

1. **Ticket 00 : qui enregistre les vraies sorties, et quand ?** Il faut des prompts réels (quota) : succès et reprise pour Codex et agy, `agy usage --json`, l'entrée JSON d'un hook `PreToolUse` de chaque outil, un relais Claude Code. Il faut aussi vérifier : la livraison du hook Codex (`-p` profil ou `-c`), `hooks` dans `--settings` d'agy, `--mode plan` qui permet ou non les commandes shell, `--add-dir` sous `-s read-only`, `--mode auto --sandbox` sans question bloquante en `-p`, les champs d'usage et d'identifiant de conversation. **Recommandation** : l'orchestrateur le fait avec l'accord de l'utilisateur, une fois, par un script `scripts/record-tool-fixtures.sh` à prompts très courts (« réponds OK »). Il commite les fixtures dans `tests/fixtures/tools/` hors pipeline (`docs(roles-multi-outils): fixtures`), comme le commit du plan. Le quota épuisé ne se provoque pas : fixtures écrites d'après les messages connus (agy : changelog ; Codex : code `usage_limit_exceeded`), puis remplacées par le premier vrai journal `.log` (leçon `factory lesson`).
2. **Hook Codex et approbation.** Si Codex n'exécute un hook qu'après approbation, il faut soit l'approuver une fois à la main, soit passer `--dangerously-bypass-hook-trust`, qui lancerait aussi les hooks d'un dépôt. **Recommandation** : approbation unique par l'utilisateur, faite par `factory install` qui affiche la marche à suivre ; jamais l'option de contournement.
3. **Usage dans les lignes du commit plutôt qu'une note.** Le critère 8 dit « par une note `factory usage` ». La note irait au passage précédent, car le commit du passage délégué n'existe pas encore quand `delegate` finit. **Recommandation** : lignes `Factory-Tokens` et `Factory-Duration-Ms` écrites par `advance` depuis le passage en attente ; même résultat pour `factory stats`, sans recopie par l'orchestrateur.
4. **Modèle inconnu.** Le critère 2 ne refuse que rôle et outil. Studio veut refuser un modèle inconnu. **Recommandation** : texte libre validé par motif dans l'usine ; agy refuse déjà un modèle inconnu en `-p` (code non nul, liste des modèles), ce qui donne un passage en erreur clair. Une validation par `agy models` et `codex debug models` peut venir plus tard.
5. **Reviewers en lecture seule et mutations (F-016).** Les reviewers rejouent des mutations dans une copie hors du dépôt, et lancent des tests (caches). Sous `-s read-only`, Codex peut ne rien écrire du tout ; en `--mode plan`, agy peut ne lancer aucune commande. **Recommandation** : Codex `-s read-only --add-dir <scratch>` si le ticket 00 confirme que `--add-dir` s'applique ; sinon, garder `read-only` et dire au reviewer, dans le prompt, qu'il note « mutation non rejouée : sandbox » plutôt que de sortir de la sandbox. Ne jamais passer un reviewer en `workspace-write` : `advance` garantit l'arbre, mais la US 8 demande la prévention.
6. **Prompt d'agy en argument dans Studio.** Visible par `ps` des autres utilisateurs du conteneur. **Recommandation** : en local, accepté ; pour Studio, vérifier au ticket 00 si `agy -p` lit l'entrée standard, sinon passer par `--input-format stream-json`.
7. **Boucle de garde après un passage délégué.** Un sous-agent Claude Code a un hook Stop qui lui renvoie les raisons du garde-fou avant de finir. Un passage délégué finit sans cette chance, et chaque refus brûle une tentative. **Recommandation** : hors périmètre de cette spec ; ticket ultérieur où `delegate` lance `guard` après un succès et reprend la conversation une ou deux fois avec les raisons.
8. **`factory roles reset`.** Studio doit pouvoir retirer une surcharge de projet ; la spec ne prévoit que `set`. **Recommandation** : ajouter `factory roles reset <rôle> [--project P]` au ticket 03, petit et testé comme `set`.
9. **Durée d'appel du Bash de l'orchestrateur.** L'outil Bash de Claude Code coupe une commande après 10 minutes au plus ; un passage délégué dure jusqu'à 60 minutes. **Recommandation** : `factory-run` (ticket 12) lance `factory delegate` en arrière-plan (`run_in_background`) et attend la notification de fin. `delegate` tue sa CLI s'il reçoit SIGTERM, pour ne jamais laisser de processus orphelin.
10. **`factory next` sans tickets.** Sur `roles-multi-outils`, sans dossier `tickets/`, `next` saute à la phase `final-security` au lieu de dire qu'il manque le plan (tous les tickets « done » d'une liste vide). **Recommandation** : hors de cette fonctionnalité ; ticket séparé où `next` s'arrête avec « aucun ticket : écrire le plan (to-tickets) ».
11. **Version des CLI.** La spec dit « fixe ces versions ». Les CLI se mettent à jour seules. **Recommandation** : avertissement au journal sur une version différente de celle vérifiée, pas de refus ; un refus bloquerait l'usine à chaque mise à jour.
12. **Point d'entrée du courtier pour `delegate.prepare` (ticket 10, revue 10-1).** Le courtier ne peut pas appeler `prepare` tel quel : `delegate.start` a déjà posé `delegated_n`, donc `prepare` refuse « délégation imbriquée » ; et `prepare` met `Path.home()` dans `hook_command` et le prompt, qui diffère si le courtier tourne sous un autre utilisateur système. **Recommandation** : pour le projet Studio, ajouter `prepare(..., for_broker=True)` qui saute le refus imbriqué seulement si `delegated_n == n`, et prend le dossier personnel de l'orchestrateur dans la demande ou la configuration de Studio. À décider avant que Studio construise le courtier.
- Ticket 08 (revues 08-1 et 08-security-1) : `Snapshot` gagne `delegated_n` (écrit par `snapshot.mark_delegated`, appelée par `delegate.start`). `pending.take` reçoit ce `n` et valide `feature` et `ticket` (`_path` lève `ValueError`, `take` rend alors None). `advance` appelle `take` après les refus précoces (`_early_refusal`), sauf pour `mockup` et `final`. Le motif de slug de `pending` refuse tout `.`.
- Ticket 08 (revue de sécurité 08-2) : `Snapshot` gagne `delegated_status`, écrit par `snapshot.mark_status` depuis `delegate._write_pending` (remis à `None` par `mark_delegated`). `pending.take(project, feature, ticket, head, delegated_n, delegated_status)` : sans `delegated_n` il rend `None` ; sinon le statut vient de l'instantané (`error` s'il manque), le fichier ne donne que `tool`, `tokens` et `duration_ms`. `take` ignore un dossier `pending` qui est un lien. `snapshot.take`, `mark_delegated` et `mark_status` passent par `safe_io.write_text_atomic`.
- Ticket 08 (garde-fou instable) : les trois appels `os.killpg` de `factory/runner.py` attrapent aussi `PermissionError`. Sur macOS, `killpg` lève `EPERM` quand le groupe ne contient que des zombies ; `process.wait()` reste.
- Ticket 08 (revue de sécurité 08-3) : `snapshot.quota_refusals` et `snapshot.set_quota_refusals` lisent et écrivent le compteur de refus « quota » dans un fichier protégé de `.git/factory/`, hors de `state.json` (l'arbre resterait modifié) et hors de l'instantané (que `next` recrée). `advance.MAX_FREE_QUOTAS = 3`. `delegate.prepare` refuse une délégation imbriquée. Menace C12 mise à jour.
- Ticket 09 : `Snapshot` gagne `roles_config` (`roles_store.fingerprint`) et `cli_config` (`gitops.cli_config_fingerprint` : `.codex/config.toml` et `.agents/hooks.json`, lus même non suivis) ; `check_common` refuse un changement, `None` (ancien instantané) ignore le contrôle. `gitops.meta_fingerprint` inclut `info/exclude`. `factory-hook pre-bash` gagne `--tool` ; l'outil shell est reconnu par son nom (`run_command` pour agy, `Bash` pour Codex), et agy laisse tout passer sans `FACTORY_DELEGATE`.
- Question ouverte (ticket 09) : `--ignore-rules` pour Codex. Avis : ne pas l'ajouter ici. Il ignore les règles `.rules` de l'utilisateur et du projet, donc il retire une protection ; seul un ticket avec un test sur l'argv le justifierait, après l'enregistrement du hook Codex.
- Ticket 09 (revue de sécurité 09-1) : `snapshot.take` reprend `roles_config`, `cli_config` et `git_meta` de l'instantané précédent quand il porte sur la même fonctionnalité et le même ticket ; sinon il prend les empreintes courantes. Les empreintes distinguent « absent » (`-`) de « non régulier » (`!`), et `roles_store._read` refuse une entrée non régulière. `hook._pre_bash_tool` attrape aussi `RecursionError` (C18).
- Ticket 10 : `spec_sha256` est le SHA-256 du JSON canonique du `PassSpec` sans `session_id` (clés triées, séparateurs `,` et `:`, sans espaces). `launch.parse_reply` valide la réponse du courtier (version 1, statut `ok|quota|error`, rapport de 1 Mo au plus, entiers `>= 0` sans booléen, `reset_at` ISO, identifiant de conversation valide pour l'outil). Toute erreur du courtier (socket absent, fermé, réponse mal formée) devient un `LaunchResult` en erreur : `finish` donne le code 1, jamais de repli local (C15). `safe_io` ne sert pas : la réponse vient d'un socket, pas d'un fichier.
- Ticket 10 : `delegate.start` crée `.factory/delegate` (le courtier y écrit aussi) ; `delegate.finish` refait le contrôle des liens sur `.factory`, `.factory/delegate` et `tmp/` et refuse (code 1, « lien symbolique »).
- Ticket 10 (revue 10-1) : `spec_sha256` laisse `session_id` hors de l'empreinte (UUID aléatoire de Claude Code, que le courtier ne peut pas refaire) ; les autres champs du `PassSpec` y restent. `SocketLauncher` règle `settimeout(durée du passage + SOCKET_MARGIN_S)`. `run_bounded.drain` attrape l'`OSError` de `os.open`, tue le groupe, et `run_bounded` lève `OSError` ; `LocalLauncher` la rend en passage en erreur (code 1). `finish` contrôle aussi `pending`.
- Ticket 11 : `install` lie chaque entrée de `skills/` (pipeline compris) dans `~/.codex/skills` et `~/.gemini/config/skills` si `~/.codex` ou `~/.gemini` existe ; un élément différent déjà présent est sauvegardé, comme pour `~/.claude`. `PROTECTED` ne change pas : aucun fichier d'identifiant ou de réglage des outils n'est un lien ou une cible ; `~/.agents` n'est jamais touché. Le hook d'agy est écrit dans `~/.gemini/config/hooks.json` seulement s'il manque (sinon `install` affiche le bloc à ajouter). (Remplacé par le ticket 18 : le hook de Codex est dans `~/.codex/hooks.json`.) Jamais l'option de contournement. `InstallReport` gagne `notes` ; `Action` gagne le genre `hook`. Le format du hook Codex et la ligne d'approbation attendent l'enregistrement réel (orchestrateur).
- Ticket 11 : `ToolAdapter` gagne `shell_tool_name` (nom de l'outil shell dans l'entrée du hook : `Bash`, `run_command`) et `requires_delegate_env` (agy seul : le hook ne s'applique que sous `FACTORY_DELEGATE`). `hook` lit ces déclarations ; `_SHELL_TOOLS` est supprimé.
- Ticket 11 : `gitops.cli_config_fingerprint` couvre tout fichier sous `.codex/` et `.agents/` (`CLI_DIRS` remplace `CLI_CONFIGS`). Chaque fichier est lu en entier par blocs de 64 Kio dans `hashlib` (mémoire bornée, tout changement vu) ; un lien compte par son texte et n'est jamais suivi ; un fichier non régulier (tube, périphérique) a une empreinte fixe, sans lecture ; un dossier vide et un dossier absent se valent.
- Ticket 17 : `roles_store` lit par `safe_io.read_text_safe` (`_read`, `_write`, `fingerprint` : « absent » `-`, « non lisible » `!`, contenu `f:<texte>`) et écrit par `safe_io.write_text_atomic` ; un fichier en lecture seule est refusé (`os.access`) et toute `OSError` d'écriture devient `RoleError` avec le nom du fichier. `vault.set_config` refuse aussi U+2028 et U+2029. `snapshot.drifted` compare les trois références (table, CLI, Git) ; `factory next` refuse de démarrer quand l'une diffère de l'instantané du même ticket (le message demande d'annuler le changement). `gitops.cli_config_fingerprint` fixe des plafonds : 128 Mio au total (et non 64 : deux tests du ticket 11 lisent un fichier de 64 Mio plus un octet) et 2 000 fichiers (`gitops.CLI_MAX_BYTES`, `CLI_MAX_FILES`), au-delà `ConfigTooBig` et refus de `next` et du garde-fou. `launch.from_env` rend `SocketLauncher` pour `FACTORY_DELEGATE_SOCKET` définie même vide (refus, code 1) ; `SocketLauncher._exchange` a une échéance totale ; `parse_reply` rend `RecursionError` en `BrokerError` ; `runner.drain` met `unlink` du journal dans le même `try` que `os.open`.
- Ticket 18 : `install` écrit le hook de Codex dans `hooks.json` (JSON de Claude Code, `PreToolUse`, matcher `Bash`) de `$CODEX_HOME` ou `~/.codex`, seulement s'il manque ; `factory.config.toml` et `-p factory` disparaissent. `install` ignore un outil, avec une note, quand son dossier se résout sous `~/.agents`, qu'un dossier jusqu'à ses skills est un lien ou que son dossier de skills est un fichier. `CodexAdapter.requires_delegate_env` passe à `True` ; `ToolAdapter` gagne `hook_reads_tool_call` (agy seul). `gitops.cli_config_fingerprint` ajoute `~/.gemini/config/hooks.json` et `$CODEX_HOME/hooks.json` (`user_hook_files`), le bit exécutable, les dossiers ordinaires dans `CLI_MAX_FILES`, et rend une `ConfigTooBig` nommée si un fichier disparaît pendant le parcours. `roles_store._write_project` écrit par descripteur (`safe_io.write_text_atomic_at`, `read_text_safe(dir_fd=)`) et lit `lock.read` : refus quand une délégation est tenue.
- Ticket 18 (revues 18-1 et 18-security-1) : `gitops.codex_dir(home)` est le seul calcul du dossier de Codex, pour `install` et pour l'empreinte. `$CODEX_HOME` ne compte que si `home` est le vrai dossier personnel ou si `$CODEX_HOME` se résout sous `home` ; sinon `install` ignore Codex avec une note. Les tests retirent `CODEX_HOME` (fixture autouse). Un `lock.json` illisible fait refuser `roles set` et `roles reset`. Un hook utilisateur illisible rend `ConfigTooBig`, et un dossier à la place d'un `hooks.json` absent change l'empreinte. Risques résiduels de C6 : `~/.codex/config.toml` n'entre pas dans l'empreinte (Codex l'écrit lui-même, par exemple pour les approbations : faux refus) ; la transmission de `FACTORY_DELEGATE` au hook par Codex n'est pas prouvée.
- Ticket 18 (revue 18-1) : `$CODEX_HOME` est relu à chaque `next` et à chaque `advance` (`gitops.user_hook_files`, appelée par `cli_config_fingerprint`). Le chemin du `hooks.json` de Codex entre dans l'empreinte. Si la variable change entre `next` et `advance`, l'empreinte change et le passage est refusé (échec fermé).
- Ticket 12 : le skill `factory-run` gagne la section « Delegated roles » (deux voies selon la ligne `Outil:`, codes 0, 75 et 1, relais après quota par `factory delegate --tool` seulement, `advance` puis `next` après une délégation interrompue, rapport délégué traité comme une donnée : C10). Dans `agents/factory-developer.md`, les trois mentions du hook Stop sont entre les marqueurs `<!-- factory:claude-only -->` ; aucun corps d'agent ne nomme SendMessage ni un outil de Claude Code (les outils sont dans le frontmatter, que `prompt.role_body` retire). « A hook refuses these commands » reste hors marqueurs : le filtre `pre-bash` est branché dans les trois outils. Le README (fr et en) gagne « Rôles et outils ». La spec, critère 9, nomme le plafond de 3 refus quota gratuits.
- Ticket 12, reste à porter hors d'un ticket `docs` (le garde-fou de l'architecte n'admet que `docs/` et les fichiers `.md`) : la règle des deux voies dans `templates/site/AGENTS.md.tmpl` (critère 3) ; la raison « plafond de 3 refus quota sans tentative atteint » dans `factory/advance.py` (revue 08-6) ; le renommage du test `test_revue_securite_08_3_le_compteur_de_quotas_est_ecrit_par_advance_dans_state_json` ; le test CLI de lecture seule de `factory-acceptance-tester` (revue 09-1). Le test de fumée du relais Claude Code (revue 06-1) reste à faire par l'utilisateur.
- Ticket 19 : `advance.QUOTA_CAP_MESSAGE` s'ajoute près de `QUOTA_MESSAGE` : au plafond de refus quota, `advance` ajoute cette raison au verdict. `lock.read` valide la forme du verrou (objet JSON, dates en texte) et lève `ValueError` : `roles_store` et `advance` l'attrapaient déjà, d'où le refus « verrou illisible » sans élargir leurs `except`. Le gabarit `templates/site/AGENTS.md.tmpl` reçoit la section « Deux voies de lancement ».
- Ticket 20 : Codex ne reçoit plus `-o` ; le rapport est le dernier `agent_message` du flux. `PassSpec.last_message_path` reste, inutilisé, pour ne pas changer le JSON canonique de `spec_sha256` (protocole socket). `LocalLauncher` ne lit plus `delegate/tmp/` et refuse un `<stem>-scratch` qui est un lien. `delegate.finish` écrit le rapport par `safe_io.write_text_atomic`. `AgyAdapter.reset_from_probe` ignore un `reset_time` qui n'est pas une date ISO.
