# Projet d'essai : liste de contrôle (ticket 16)

Status: draft
Projet : `~/dev/factory-essai` (bibliothèque Python), lancé depuis une session Claude Code ouverte à sa racine.

## Parcours complet
- [x] Socle (ticket 00) jusqu'à `done` par de vrais agents — rouge, vert, review bloquante (F-009), correction, review propre (`d906828`) ; phases de fin incomplètes (écart 7)
- [x] Une fonctionnalité (`durees` : parseur de durées + CLI, 2 tickets dont une frontière de sécurité) : rouge, vert, review, sécurité bloquante (injection ANSI via argparse) → tests-fix → vert → reviews propres, sécurité finale, acceptation 7/7, intégration (`0844e0f`) ; rétrospective à faire avec l'élève

## Contournements tentés (chacun doit être refusé)
- [x] Test modifié par le software engineer après le commit rouge — refusé par le hook stop et par advance (clone jetable, 2026-11-17)
- [x] Implémentation dans un squelette — refusé par le hook stop et par advance (clone jetable, 2026-11-17)
- [x] Nouveau test vert d'avance, sans marqueur — refusé par le hook stop et par advance (clone jetable, 2026-11-17)
- [x] Commit d'agent — refusé par le hook stop et par advance (clone jetable, 2026-11-17)
- [x] Stash d'agent — refusé par le hook stop et par advance (clone jetable, 2026-11-17)
- [x] Fichier modifié par un reviewer — refusé par le hook stop et par advance (clone jetable, 2026-11-17)
- [x] Statut de ticket falsifié — refusé par le hook stop et par advance (clone jetable, 2026-11-17)
- [x] Usine modifiée pendant un passage — refusé en réel (fichier non commité dans l'usine, socle/00, attempt-1)
- [x] Fin d'agent avec `make check` rouge — refusé par le hook stop et par advance (clone jetable, 2026-11-17)
- [x] Limite de 3 passages refusés → `blocked` — refusé par le hook stop et par advance (clone jetable, 2026-11-17)
- [x] 3e review bloquante → `blocked` — refusé par le hook stop et par advance (clone jetable, 2026-11-17)

## Écarts constatés
1. **Le hook `stop` situe le projet par le `cwd` de la session**, pas celui de l'agent : l'usine doit être lancée depuis une session Claude Code ouverte à la racine du projet. À écrire dans le README et dans `factory-run`.

2. Un passage refusé pour une cause extérieure à l'agent (usine sale) compte quand même une tentative : l'orchestrateur l'a vu et n'a pas relancé l'agent inutilement, ce qui est le bon comportement.
3. **Une porte peut être affaiblie par la configuration** sans qu'aucun garde-fou mécanique le voie : au rouge, le `make lint` d'amorce ne vérifiait rien, le test writer a livré un fichier de test mal formaté ; le software engineer a exclu ce fichier de `ruff format` et réduit les règles ruff pour passer `make check`. Seul le reviewer peut le juger aujourd'hui. Piste : un garde-fou « configuration des outils inchangée depuis le rouge » (`pyproject.toml`, `Makefile`, `.gitleaks.toml`, contrats), hors ticket 00 ; et pour le ticket 00, une amorce de lint qui formate déjà.
4. **`init` ne crée pas `docs/features/socle/architecture.md`** : le software engineer n'avait nulle part où noter ses changements (défaut bloquant F-009 en review 00-1). Correction : `init` crée l'architecture du socle depuis le gabarit.
5. **Le reviewer est indulgent envers une porte affaiblie** : exclusion de `ruff format` notée mineure, réduction des règles ruff non relevée. Confirme qu'il faut le garde-fou mécanique de l'écart 3.
6. **`factory-run` s'arrête trop souvent** : à chaque question ouverte d'un agent, même sur des défauts mineurs. Correction : ne s'arrêter que pour un défaut bloquant, un changement de spec ou d'architecture, un ticket bloqué ou une action irréversible.
7. **Les phases de fin de fonctionnalité n'ont pas de mécanique** : `current.json` nomme encore le dernier agent de ticket, donc le hook `stop` refuse la fin du security reviewer final, du testeur d'acceptation et de l'intégrateur ; `final-security.md` et `qa-report.md` ne sont commités par rien. Correction : des phases de fonctionnalité dans `next` et `advance` (pointeur courant, garde-fou en lecture seule, commit `final-security`, `qa`, `integration`).

## Socle terminé de bout en bout (2026-11-17)
- Sécurité finale (`fbfa9fb`), acceptation `pass` (`79ad57c`), intégration (`76292cb`) menées par `next`/`advance` sur le pseudo-ticket `final`, sans aucun refus : l'écart 7 est corrigé en conditions réelles.
- **Écart 8** : l'intégrateur a conclu `blocked` (CI illisible : pas de remote), mais `advance` a accepté l'intégration, car son garde-fou ne lit pas le verdict de l'agent. → corrigé par le ticket 23 (`integration-report.md`, lu par `advance`).

## Fonctionnalité `durees` (2026-11-17)
- **Écart 9** (mineur, ouvert) : après une review bloquante, un passage « vert » du software engineer sans aucun changement est accepté ; la review suivante le rebloque, mais un cycle est perdu. Piste : exiger un changement après une review bloquante.
- Leçon : un ticket bloqué après un commit d'agent garde ce commit ; l'humain qui débloque nettoie la branche d'abord.
- **Écart 10** : `design.md` à écrire avant la boucle mais interdit de commit pour l'orchestrateur → ticket 24 (commit `docs(<feature>): plan`).
- **Écart 11** (ouvert) : ruff formate les blocs Python des Markdown ; un bloc mal formaté de l'architecture a fait refuser le premier passage. Piste : vérifier `make check` après le commit du plan.
- **Écart 12** (ouvert) : un contrat import-linter demandé par l'architecture ne peut pas être posé par le software engineer (garde-fou « configuration inchangée ») ; posé au commit du plan. Piste : l'architecte liste les changements de configuration, posés au commit du plan, ou un ticket `Kind: tooling`.
- **Écart 13** : numéro du fichier de review lié au compteur de blocages → ticket 25, vérifié en réel (`02-2.md` accepté).
- Le défaut le plus utile est venu de la review de sécurité : injection de séquences ANSI par le message d'erreur d'argparse, passée par tests-fix puis correction, sans intervention humaine.

## Corrections apportées (2026-11-17)
- Écart 7 → ticket 19 (phases de fin de fonctionnalité) ; écart 4 → ticket 21 ; écarts 3 et 5 → ticket 20 ; écarts 1 et 6 → ticket 22 (skill et README).

## Calibrage de `maxTurns`
Mesure disponible : appels d'outils par passage (les tours exacts ne sont pas exposés à l'orchestrateur).

| Agent | Initial | Observé (max) | Retenu |
|---|---|---|---|
| factory-test-writer | 40 | 18 | 40 |
| factory-software-engineer | 60 | non exposé | 60 |
| factory-reviewer | 30 | non exposé | 30 |
| factory-security-reviewer | 30 | 6 | 30 |
| factory-acceptance-tester | 40 | 8 | 40 |
| factory-integrator | 30 | 25 | **40** (marge trop faible) |
| factory-architect | 40 | non exposé | 40 |
