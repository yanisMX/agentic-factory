# Architecture : Agentic Factory (projet)

Ce document décrit l'usine telle qu'elle est dans le code. Le détail de chaque fonctionnalité vit dans `docs/features/<slug>/architecture.md`, section « Changements d'architecture » comprise.

- Socle, machine à états, garde-fous, hooks : [agentic-factory](features/agentic-factory/architecture.md).
- Un outil d'agent par rôle : [roles-multi-outils](features/roles-multi-outils/architecture.md).

## Règles

Hexagonale. Le cœur est pur : `machine`, `roles`, `prompt`, `tools` (contrats import-linter, `make check`). Seuls `gitops` et `runner` lancent des processus. Seul `launch` ouvre un socket ou une connexion réseau. Seuls `cli` et `hook` parlent au terminal.

## Un outil d'agent par rôle (roles-multi-outils)

Chaque rôle de `machine.ROLES` est tenu par `claude-code` (défaut), `codex` ou `agy`.

| Module | Rôle |
|--------|------|
| `roles` (pur) | Table des rôles : `RoleSetting`, `resolve`, `validate`, `effective`. Une section projet remplace toute l'entrée de l'usine. |
| `roles_store` | Lit et écrit `config.toml` de l'usine et `<projet>/.factory/config.toml` (ignoré par Git) ; `factory roles`, `roles set`, `roles reset`. |
| `next_step` | `plan_step` (lecture seule) et `next_step` (enregistre) ; `factory next` affiche l'outil. |
| `prompt` (pur) | Prompt d'un rôle : corps de `agents/<rôle>.md`, skills à lire, brief. |
| `tools/` (pur) | Un adaptateur par CLI (`codex`, `agy`, `claude`) : ligne de commande, environnement, flux, quota, hook. Types communs dans `tools/base.py`. |
| `runner.run_bounded` | Lance la CLI dans son groupe de processus, borne la durée, écrit le flux brut dans un fichier. |
| `launch` | `LocalLauncher` ; `SocketLauncher` (client du courtier Studio, `FACTORY_DELEGATE_SOCKET`, sans repli local). |
| `delegate` | `prepare` (relit l'étape, construit le `PassSpec`) et `finish` (rapport dans `.factory/delegate/`, conversation, passage en attente, journal). `factory delegate`, code 75 pour un quota. |
| `conversations`, `safe_io` | Reprise après le commit rouge, conversation neuve après une review bloquante ; lectures et écritures sans lien symbolique. |
| `pending`, `usage` | Passage en attente lu par `advance` : usage dans les lignes du commit, durée dépassée = refus compté, quota = refus non compté (plafond de 3). |
| `hook`, `snapshot` | `factory-hook pre-bash --tool`, lecture seule des reviewers, empreinte de la configuration des rôles dans l'instantané. |
| `install` | Skills dans les dossiers de Codex et d'Antigravity, sans toucher leurs identifiants. |

`factory advance` reste le seul juge. Aucune CLI tierce ne tourne avec `danger-full-access` ou une option de contournement ; l'environnement retire les jetons non destinés à l'outil.

Écarts au plan, notes de revues et menaces : voir « Changements d'architecture » et « Menaces et protections » de la fonctionnalité. Points restants : relais Claude Code et essai manuel avec les vraies CLI (agy développeur, codex reviewer), à faire par l'utilisateur.
