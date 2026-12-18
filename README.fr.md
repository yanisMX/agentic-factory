# Agentic Factory

*[English](README.md)*

Usine logicielle agentique locale pour [Claude Code](https://claude.com/claude-code). Chaque ticket traverse un cycle TDD mené par des agents spécialisés : tests rouges, code vert, review, sécurité, acceptation, intégration. **La machine décide, le LLM exécute** : les transitions, les verdicts et les commits sont produits par du code testé, jamais par la bonne volonté d'un agent.

> **Statut : projet terminé (décembre 2026).** L'usine n'évolue plus. Le dépôt reste public comme retour d'expérience : voir [Retour d'expérience](#retour-dexpérience).

## Retour d'expérience

J'ai construit cette usine pour une question : des garde-fous mécaniques peuvent-ils rendre fiable un développement mené par des agents ? Après deux versions et trois projets réels (factory-essai, kanban-agent et l'usine elle-même), la réponse est oui, mais pas à un coût acceptable pour mon usage.

### Ce qui a marché

- **Les garde-fous tiennent.** Les 11 tentatives de contournement ont toutes été refusées, par le hook et par `advance` ([liste de contrôle](docs/features/agentic-factory/essai/controle.md)).
- **Le TDD imposé trouve de vrais défauts.** Sur kanban-agent, les revues ont trouvé 28 défauts bloquants sur les tests, 9 bugs et 8 écarts à la spec.
- **Le cœur reste petit et testé.** La machine à états est pure, sans I/O. La suite compte 1 371 tests.
- **Le journal rend le travail lisible.** Un autre LLM peut reprendre un projet en lisant `docs/journal.md`.

### Ce qui n'a pas marché

- **Le coût en temps.** Sur kanban-agent, un ticket prenait environ 30 minutes actives. Une fonctionnalité de 24 tickets prenait 12 heures actives.
- **La friction.** Sur 50 passages refusés, environ 22 venaient de la forme, pas du fond : format de revue, squelettes de tests, erreurs d'orchestration.
- **La rigidité.** Les tests du commit rouge sont intouchables. Quand un test était faux, il fallait une correction manuelle. Sur la dernière fonctionnalité (roles-multi-outils, 20 tickets), le journal compte 31 corrections manuelles de tests pour 129 passages acceptés.
- **Le contexte.** Six agents et une vingtaine de skills chargés dans chaque session alourdissent le contexte de l'agent, même hors de l'usine.

La v2 ([spec](docs/features/v2/spec.md)) a retiré une partie du poids : profil light, une seule revue finale, gardes simplifiées. L'objectif d'un site en ligne en 2 heures environ n'a pas été mesuré sur un site pilote.

### Décision

J'arrête l'usine. Je garde ses principes et je retire la machinerie :

- TDD et `make check` vert avant chaque commit ;
- revue humaine avant toute fusion, tout push et tout déploiement ;
- un journal par projet ;
- des consignes courtes dans `CLAUDE.md` à la place des agents et de la machine à états.

### Leçon principale

Plus d'agents ne donne pas un meilleur résultat. Une garantie mécanique a un prix : elle se justifie pour une frontière de sécurité, pas pour chaque ticket. Je commence maintenant par le système le plus simple, je mesure, et je n'ajoute un garde-fou que quand un échec réel le demande.

## Pourquoi

Un agent seul qui « écrit le code et les tests » peut affaiblir un test pour le faire passer, commiter du travail incomplet ou laisser la documentation dériver. Les consignes ne suffisent pas : il faut des garde-fous qu'il ne peut pas contourner.

## Garanties

| Règle | Comment elle est garantie |
|---|---|
| Les tests sont écrits avant le code | À l'étape « tests », chaque critère du ticket a un test rouge qui le cite (`critère N`). Les tests du commit rouge restent intacts jusqu'au vert. |
| Le code ne triche pas sur les tests | À l'étape « code », le même développeur, repris après le commit rouge, ne peut modifier ni un test du commit rouge, ni la configuration des contrôles |
| Aucun agent ne commite | Seul `factory advance` commite, après le garde-fou ; un instantané détecte commit, reset, stash ou changement de branche |
| Les reviewers ne modifient rien | Arbre de travail inchangé, vérifié après chaque passage |
| Les boucles s'arrêtent | 3 passages refusés ou 3 reviews bloquantes → ticket `blocked`, décision humaine |
| L'irréversible reste humain | Merge, push et déploiement passent par l'utilisateur |

Chaque garde-fou est rejoué deux fois : par le hook de fin d'agent (retour immédiat à l'agent) et par `factory advance` (garantie, même si le format des hooks change).

## Installation

Prérequis : `uv`, `git`, `make`, `gitleaks`.

```bash
git clone https://github.com/yanisMX/agentic-factory.git ~/dev/agentic-factory
cd ~/dev/agentic-factory && uv sync
./install.sh --dry-run   # relire ce qui sera lié et sauvegardé
./install.sh             # liens dans ~/.claude, sauvegarde horodatée de l'existant
```

Puis **relancer Claude Code** pour charger les agents et les skills. `install` ne touche jamais `skills/synced/`, `projects/`, `settings.json` ni les identifiants.

## Utilisation

Ouvrir Claude Code **à la racine du projet** : le hook des agents situe le projet par le dossier de la session.

```bash
~/.claude/agentic-factory-bin/factory init   # gabarits, socle, ticket 00
```

Dans Claude Code :

1. `/factory-run socle` : le ticket 00 pose l'outillage (`make check` à 5 portes, CI).
2. Pour chaque fonctionnalité : spec (`/grilling`, `/to-spec`), architecture (`factory-architect`), tickets (`/to-tickets`), puis `/factory-run <fonctionnalité>`.

À tout moment, sans rien lancer : `~/.claude/agentic-factory-bin/factory next <fonctionnalité>`.

## Profil light : petits projets

> **Le profil `light` est expérimental.** Ses transitions sont couvertes par les tests, mais il n'a pas encore tourné sur un vrai projet avec de vrais agents. Le profil `full`, si.

Pour une petite fonctionnalité (5 tickets au plus, sans interface, sans authentification ni secrets), écrire `Profile: light` dans `spec.md`. Les garanties restent ; la cérémonie part :

| | `full` | `light` |
|---|---|---|
| Socle d'un projet neuf | ticket 00, mené par des agents | `factory init --light` : outillage Python posé directement |
| Plan | spec, architecte, tickets, design | `spec.md` avec une section Plan, tickets, une validation |
| Par ticket | rouge, vert, review (+ sécurité) | rouge, vert (+ sécurité si `Security boundary: yes`) |
| Fin | sécurité finale, acceptation, intégration, rétrospective | une revue finale (`final-review`) sur le diff complet |

Ordre de grandeur pour 3 tickets : ~7 passages d'agents au lieu de ~19 (estimation, pas encore mesurée).

## Agents

`factory-architect`, `factory-developer`, `factory-reviewer`, `factory-security-reviewer`, `factory-acceptance-tester`, `factory-integrator`. Le contrat commun est dans `skills/pipeline/ARTIFACTS.md`.

Le développeur travaille en deux étapes sur un même ticket : les tests rouges, puis, repris par l'orchestrateur (SendMessage) après le commit rouge, le code. Il garde ainsi le contexte du ticket, et le garde-fou de chaque étape reste celui de la phase. Après une review bloquante, l'orchestrateur lance un développeur neuf. Pour un développeur tenu par Codex ou agy, `factory delegate` applique la même règle : reprise de la conversation après le commit rouge, conversation neuve après une review bloquante.

## Rôles et outils

Claude Code orchestre toujours. Chaque rôle peut être tenu par un autre outil : Claude Code, Codex (`codex`) ou Antigravity (`agy`). Un second modèle relit alors le travail de l'auteur, et la charge se répartit sur plusieurs abonnements.

```bash
factory roles                                   # outil, modèle, effort, durée maximale et source de chaque rôle
factory roles set developer agy --model M --effort high
factory roles set reviewer codex --project .    # ce projet seulement
factory roles reset reviewer --project .        # retour au réglage de l'usine
```

- La table de l'usine est dans `$XDG_CONFIG_HOME/agentic-factory/config.toml`. Un projet remplace un rôle dans `.factory/config.toml`, ignoré par Git. L'entrée du projet remplace toute l'entrée de l'usine pour ce rôle.
- Sans table, chaque rôle reste sur Claude Code : rien ne change.
- Rôles : `architect`, `developer`, `reviewer`, `security-reviewer`, `acceptance-tester`, `integrator`. Efforts : de `low` à `max` (et `ultra` pour Codex). Durée maximale : 60 minutes par défaut, 1440 au plus.
- Change la table entre deux tickets, jamais pendant un passage : `advance` refuse un passage pendant lequel la table a changé.

Quand `factory next` affiche une ligne `Outil: <outil>/<modèle>`, l'orchestrateur lance `factory delegate <fonctionnalité> <ticket>` au lieu d'un sous-agent. La commande construit le prompt à partir de `agents/<rôle>.md`, lance la CLI de l'outil sans interface dans le projet, et écrit le rapport final dans `.factory/delegate/<fonctionnalité>-<ticket>-<n>.md`.

| Code de sortie | Sens | Étape suivante |
|---|---|---|
| 0 | rapport écrit | le lire, puis `factory advance` (jetons et durée vont dans le commit) |
| 75 | quota épuisé (heure de remise à zéro si l'outil la donne) | attendre, ou relancer ce passage par `factory delegate <fonctionnalité> <ticket> --tool <autre outil>` |
| 1 | erreur, ou durée maximale dépassée | `factory advance`, qui compte le passage comme refusé |

`--tool` et `--model` changent un seul passage, jamais la table ; le journal note la substitution. `factory advance` reste le seul juge, quel que soit l'outil : il rejoue les mêmes garde-fous. Un passage délégué n'a pas de hook de fin d'agent : `advance` est son seul garde-fou.

**Rôles en lecture seule.** Un reviewer Codex tourne dans la sandbox `read-only` : il ne peut pas rejouer une mutation, et sa review le dit. **Antigravity a ici une vraie limite :** en `--mode plan`, agy refuse toute commande shell, même en lecture. Un reviewer agy ne peut lancer ni les tests ni `git diff`. Préfère Codex ou Claude Code pour les rôles reviewer, security-reviewer et acceptance-tester.

**Hooks.** Le filtre `pre-bash` de l'usine (ni commit, ni reset, ni push…) est branché dans chaque outil quand sa CLI le permet. C'est une prévention ; la garantie reste `advance`.

- Claude Code : passé par `--settings` à chaque passage.
- Codex : `factory install` écrit le hook dans `~/.codex/hooks.json` (ou `$CODEX_HOME/hooks.json`), seulement si le fichier manque ; sinon il affiche le bloc à ajouter. Codex demande d'approuver le hook une fois : lance `codex` une fois et accepte-le, comme `install` l'explique. Toute modification du fichier redemande l'approbation. L'usine n'utilise jamais `--dangerously-bypass-hook-trust`.
- agy : `factory install` écrit le hook dans `~/.gemini/config/hooks.json` s'il manque. Un hook d'agy en erreur laisse passer la commande.

**Risques restants.**

- Les outils tournent sous le même utilisateur système : chacun peut lire sur le disque les fichiers d'identifiants des autres (`~/.codex/auth.json`, `~/.gemini/…`). Seules les variables d'environnement sont filtrées. Studio lève ce risque avec un utilisateur système par outil.
- Le prompt et le code du projet partent chez le fournisseur de chaque outil choisi. Codex peut lire `.env` ; agy le protège.
- `~/.codex/config.toml` est hors de l'empreinte contrôlée par `advance`, car Codex l'écrit lui-même (approbations). Une modification pendant un passage passe inaperçue.
- Rien ne prouve que Codex transmet `FACTORY_DELEGATE` à son hook. Sinon, le hook de Codex ne refuse rien.
- Le relais Claude Code (`--tool claude-code`) n'a pas encore mené un rôle qui écrit des fichiers : un test de fumée manuel reste à faire.

## Mesurer

`factory usage <fonctionnalité> <ticket> --tokens N --duration-ms N` rattache l'usage au dernier passage du ticket, par une note Git (`refs/notes/factory`). `factory advance` accepte aussi ces deux options. `git push` n'envoie pas les notes : lance `git push origin refs/notes/factory`. `stats` mesure les agents, pas la session de l'orchestrateur (`/usage` dans Claude Code). `factory stats <fonctionnalité>` en tire, par agent et au total : les passages, les passages refusés, les jetons et la durée. Une valeur absente est comptée « inconnue », jamais 0. Une section « Durée par phase » donne aussi la durée réelle de chaque phase, lue dans la date des commits d'advance : médiane, maximum et temps agent. L'écart entre durée réelle et temps agent montre l'attente et l'orchestration. On compare une fonctionnalité à une autre en ne changeant qu'une chose à la fois.

## Développement de l'usine

```bash
make check       # ruff, mypy strict, invariants d'imports, gitleaks, pytest
```

Architecture hexagonale : un cœur pur (machine à états, sans entrée-sortie, vérifié par import-linter) et des adaptateurs minces (CLI, hook). L'usine n'a aucune dépendance d'exécution. Spec, architecture, tickets et projet d'essai : `docs/features/agentic-factory/`.

## Licence

MIT, voir [LICENSE](LICENSE). Les skills reprises de [mattpocock/skills](https://github.com/mattpocock/skills) gardent leur licence MIT (`LICENSES/`).
