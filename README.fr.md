# Agentic Factory

*[English](README.md)*

Usine logicielle agentique locale pour [Claude Code](https://claude.com/claude-code). Chaque ticket traverse un cycle TDD mené par des agents spécialisés : tests rouges, code vert, review, sécurité, acceptation, intégration. **La machine décide, le LLM exécute** : les transitions, les verdicts et les commits sont produits par du code testé, jamais par la bonne volonté d'un agent.

## Pourquoi

Un agent seul qui « écrit le code et les tests » peut affaiblir un test pour le faire passer, commiter du travail incomplet ou laisser la documentation dériver. Les consignes ne suffisent pas : il faut des garde-fous qu'il ne peut pas contourner.

## Garanties

| Règle | Comment elle est garantie |
|---|---|
| Les tests sont écrits avant le code | À l'étape « tests », le développeur n'écrit que des tests et des squelettes vérifiés par analyse syntaxique ; ses nouveaux tests doivent échouer sur `AssertionError` ou `NotImplementedError` |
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

Le développeur travaille en deux étapes sur un même ticket : les tests rouges, puis, repris par l'orchestrateur (SendMessage) après le commit rouge, le code. Il garde ainsi le contexte du ticket, et le garde-fou de chaque étape reste celui de la phase. Après une review bloquante, l'orchestrateur lance un développeur neuf.

## Mesurer

`factory usage <fonctionnalité> <ticket> --tokens N --duration-ms N` rattache l'usage au dernier passage du ticket, par une note Git (`refs/notes/factory`). `factory advance` accepte aussi ces deux options. `git push` n'envoie pas les notes : lance `git push origin refs/notes/factory`. `stats` mesure les agents, pas la session de l'orchestrateur (`/usage` dans Claude Code). `factory stats <fonctionnalité>` en tire, par agent et au total : les passages, les passages refusés, les jetons et la durée. Une valeur absente est comptée « inconnue », jamais 0. Une section « Durée par phase » donne aussi la durée réelle de chaque phase, lue dans la date des commits d'advance : médiane, maximum et temps agent. L'écart entre durée réelle et temps agent montre l'attente et l'orchestration. On compare une fonctionnalité à une autre en ne changeant qu'une chose à la fois.

## Développement de l'usine

```bash
make check       # ruff, mypy strict, invariants d'imports, gitleaks, pytest
```

Architecture hexagonale : un cœur pur (machine à états, sans entrée-sortie, vérifié par import-linter) et des adaptateurs minces (CLI, hook). L'usine n'a aucune dépendance d'exécution. Spec, architecture, tickets et projet d'essai : `docs/features/agentic-factory/`.

## Licence

MIT, voir [LICENSE](LICENSE). Les skills reprises de [mattpocock/skills](https://github.com/mattpocock/skills) gardent leur licence MIT (`LICENSES/`).
