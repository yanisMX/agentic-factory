# Spec : agentic-factory v2, par soustraction

Status: approved
Profile: full

## Problem Statement

Je veux passer d'une idée de site à un site en ligne beau et agréable à utiliser, en environ 2 heures de travail de l'usine. Aujourd'hui, l'usine met environ 30 minutes de temps actif par ticket sur kanban-agent, et une fonctionnalité de 24 tickets prend 12 heures actives. Le temps ne part pas dans l'écriture du code :

- le garde relance toute la suite à chaque passage (environ 6 minutes en série sur kanban-agent) ;
- 50 passages refusés, dont environ 22 de friction : format de revue, squelettes, erreurs d'orchestration ;
- le profil full partout : architecte, revue par ticket, revue de sécurité, acceptance, intégration.

Il manque aussi le déploiement : chaque nouveau site refait le pipeline à la main, et le Caddy de kanban-agent tient les ports 80 et 443, ce qui empêche un 2ᵉ site sur le serveur.

Enfin, je travaille avec plusieurs LLM. Rien ne dit à un LLM qui arrive sur un projet ce qui a été fait, ni si un autre LLM y travaille déjà : les agents peuvent se marcher dessus.

## Solution

Une v2 de l'usine, construite par soustraction dans le même dépôt :

- **Un chemin par défaut court** (profil light) : spec avec une direction visuelle, maquette cliquable, 3 tickets au plus, un développeur par ticket (tests rouges puis code), une revue finale unique (sécurité, interface, accessibilité), puis déploiement. Deux validations humaines seulement : la spec avec sa maquette et ses tickets, puis la mise en production.
- **Un seul jeu de gardes**, plus simple, pour les deux profils. Le profil full ne garde que ses phases en plus.
- **Un point de départ « site »** : une app web FastAPI et SQLite pour l'API, React, Vite, TypeScript, shadcn/ui et Tailwind pour le front, prête à déployer.
- **Un déploiement en deux niveaux** : un dépôt socle par serveur (Caddy partagé, liste des sites) et un kit par site (dépôt GitHub, CI, déploiement par clé bridée, sous-domaine automatique).
- **Un journal par projet et un verrou** : tout LLM relit le journal pour reprendre le travail, et un seul orchestrateur travaille à la fois.
- **Une mémoire Obsidian** : un coffre `agentic-factory`, dans un dépôt git privé, garde une note par projet, les leçons de l'usine et les idées de sites.

## User Stories

### Chemin par défaut
1. En tant qu'utilisateur, je veux décrire une idée de site et obtenir une spec courte et au plus 3 tickets, afin de valider le périmètre en une fois.
2. En tant qu'utilisateur, je veux une seule pile (FastAPI et SQLite, React, Vite, TypeScript, shadcn/ui et Tailwind), afin de ne pas trancher une question technique à chaque site.
3. En tant qu'utilisateur, je veux que l'usine coupe une idée trop grande en une v1 de 3 tickets, afin de tenir le budget.
4. En tant qu'utilisateur, je veux n'intervenir que deux fois (spec, maquette et tickets, puis mise en production), afin de laisser l'usine travailler seule entre les deux.
5. En tant qu'utilisateur, je veux qu'un même développeur écrive les tests rouges puis le code d'un ticket, afin d'éviter de relire le ticket deux fois.
6. En tant qu'utilisateur, je veux une seule revue finale, avec une section sécurité, afin de supprimer la revue par ticket.
7. En tant qu'utilisateur, je veux qu'une revue finale bloquante produise un seul ticket de correction groupé, puis une 2ᵉ revue, afin de corriger sans boucler.
8. En tant qu'utilisateur, je veux que l'usine s'arrête et me demande quoi faire au 2ᵉ blocage de la revue finale, afin de ne pas brûler du temps sans fin.
9. En tant qu'utilisateur, je veux que mon 2ᵉ « oui » autorise la fusion et que la fusion déclenche le déploiement, afin de ne jamais déployer à la main.
10. En tant qu'utilisateur, je veux que les choix faits par l'usine sans moi soient listés dans un résumé final, afin de les relire.

### Gardes
11. En tant qu'utilisateur, je veux que les tests du commit rouge restent intouchables, afin qu'un agent ne puisse pas affaiblir un test pour passer au vert.
12. En tant qu'utilisateur, je veux que la configuration des contrôles reste inchangée pendant un ticket, afin qu'aucune porte ne s'affaiblisse.
13. En tant qu'utilisateur, je veux que les tests existants restent verts et que `make check` soit vert, afin de ne rien casser.
14. En tant qu'utilisateur, je veux que seul `advance` commite, afin que chaque commit soit jugé.
15. En tant que développeur agent, je veux qu'un test rouge puisse échouer pour n'importe quelle raison, sauf une erreur qui empêche de lancer toute la suite, afin de ne plus écrire de squelettes au format strict.
16. En tant que développeur agent, je veux que chaque critère du ticket ait au moins un test rouge, et qu'un test de contrôle déjà vert soit accepté sans marqueur, afin de ne plus être refusé pour un témoin.
17. En tant que relecteur agent, je veux un format de revue minimal (`Status: clean|blocking` et une ligne par défaut), afin que mon rapport ne soit plus refusé pour sa forme.
18. En tant qu'utilisateur, je veux que les mêmes gardes s'appliquent aux deux profils, afin d'avoir moins de code à maintenir.

### Profil full
19. En tant qu'utilisateur, je veux garder le profil full pour une app avec comptes, authentification, paiement ou un ticket de frontière de sécurité, afin que kanban-agent garde ses revues.
20. En tant qu'utilisateur, je veux que kanban-agent passe à la v2 sans migration de son `state.json`, afin de ne rien reprendre à la main.
21. En tant qu'utilisateur, je veux que le garde lance la suite en parallèle quand pytest-xdist est installé, afin de gagner plusieurs minutes par passage (ticket 40).

### Journal et coordination
22. En tant que LLM orchestrateur, je veux un journal `docs/journal.md` dans le dépôt du projet, afin de savoir ce qui a été fait.
23. En tant que LLM orchestrateur, je veux que l'usine écrive une ligne par événement (`next`, `advance`, refus, revue), afin que le journal ne dépende pas de ma bonne volonté.
24. En tant que LLM, je veux ajouter une note avec `factory log "<note>"`, afin de noter une décision, un blocage ou une étape en cours.
25. En tant que LLM, je veux que chaque ligne suive le même format (date et heure, outil et modèle, ticket, phase, action, état), afin de la relire sans ambiguïté.
26. En tant qu'utilisateur, je veux un journal en ajout seul, afin qu'aucune ligne ne soit effacée ou réécrite.
27. En tant qu'utilisateur, je veux un bloc de synthèse de 5 lignes à la fin de chaque fonctionnalité (livré, décisions, dette, mesures de temps), afin de voir l'essentiel sans tout relire.
28. En tant que LLM orchestrateur, je veux prendre le verrou du projet avec `factory claim`, afin qu'un autre orchestrateur ne travaille pas en même temps.
29. En tant que LLM orchestrateur, je veux qu'un verrou sans activité depuis 30 minutes expire, et que `factory claim --force` le reprenne avec une trace dans le journal, afin qu'une session fermée ne bloque pas le projet.
30. En tant que LLM orchestrateur, je veux que `factory next` affiche le verrou, tout le journal et l'étape suivante, afin de reprendre le travail sans autre lecture.
31. En tant qu'utilisateur, je veux que les consignes d'orchestration soient dans l'`AGENTS.md` du projet, afin que Codex et les autres outils les suivent ; `CLAUDE.md` pointe vers lui.

### Point de départ « site »
32. En tant qu'utilisateur, je veux qu'une commande pose un projet de site neuf (FastAPI et React avec shadcn/ui) avec `make check` vert, afin que le premier ticket écrive du métier.
33. En tant qu'utilisateur, je veux que ce projet contienne un Dockerfile, une route `/health`, un fichier `<site>.caddy`, la CI et les workflows de déploiement, afin qu'il soit déployable dès le début.
34. En tant qu'utilisateur, je veux qu'un dépôt GitHub privé soit créé pour chaque site avec `gh`, afin qu'un site ne puisse pas casser un autre site.

### Déploiement
35. En tant qu'utilisateur, je veux un dépôt socle privé (cloud-init, Caddy partagé, `sites.yml`) avec son propre pipeline, afin que le serveur ne se modifie que par un pipeline.
36. En tant qu'utilisateur, je veux qu'ajouter un site au serveur soit une ligne dans `sites.yml`, préparée par l'usine, afin de ne pas me connecter au serveur.
37. En tant qu'utilisateur, je veux un sous-domaine automatique `<site>.<domaine>` par DNS générique, afin de ne pas régler le DNS à chaque site.
38. En tant qu'utilisateur, je veux qu'un site se déploie par sa propre clé bridée, qui ne peut déployer que lui, afin de cloisonner les sites.
39. En tant qu'utilisateur, je veux que le point d'entrée d'un site n'écrive que son propre `<site>.caddy`, et qu'une configuration Caddy invalide fasse échouer son déploiement sans couper les autres sites, afin de protéger le serveur.
40. En tant qu'utilisateur, je veux que la spec déclare `Visibility: public` ou `private`, afin de choisir la finalité du dépôt.
41. En tant qu'utilisateur, je veux qu'un dépôt `public` passe en public au déploiement seulement après un scan de secrets de tout l'historique, journal compris, afin de ne jamais publier une clé.
42. En tant qu'utilisateur, je veux que le déploiement ne tourne jamais sur une PR venue d'un fork, afin qu'un inconnu ne puisse pas déployer avec mes secrets.
43. En tant qu'utilisateur, je veux migrer kanban-agent vers le Caddy partagé avant le pilote, avec une coupure courte acceptée, afin de libérer les ports 80 et 443.

### Mesure
44. En tant qu'utilisateur, je veux mesurer le temps entre mon « oui » sur la maquette et le HTTPS avec le journal et `factory stats`, afin de suivre l'objectif d'environ 2 heures.

### Interface et maquette
45. En tant qu'utilisateur, je veux une direction visuelle de 5 lignes dans la spec (produit, caractère, univers, moment fort, signature), écrite avec la skill `frontend-design`, afin que chaque site ait son propre caractère.
46. En tant qu'utilisateur, je veux une maquette cliquable construite dans le projet, avec shadcn/ui et des données fictives, avant les tickets, afin de valider l'interface avant de construire le backend.
47. En tant qu'utilisateur, je veux voir la maquette en captures mobile (390 px) et bureau (1440 px), et pouvoir la lancer en local, afin de la juger sans lire de code.
48. En tant qu'utilisateur, je veux que la maquette devienne l'interface du site, afin de ne pas refaire le travail.
49. En tant qu'utilisateur, je veux que la revue finale juge l'interface sur des captures mobile et bureau, avec l'audit `unslop` et un contrôle d'accessibilité WCAG AA, afin que le site soit beau, fluide et utilisable.
50. En tant qu'utilisateur, je veux que les défauts d'interface trouvés aillent dans le ticket de correction groupé, sans nouvelle validation de ma part, afin de ne pas ajouter d'arrêt.

### Mémoire Obsidian
51. En tant qu'utilisateur, je veux un coffre Obsidian `agentic-factory` dans un dépôt git privé, afin de garder une mémoire versionnée, lisible aussi par un agent sur le serveur.
52. En tant qu'utilisateur, je veux une note par projet dans le coffre (statut, décisions avec leurs raisons, lien vers le journal du dépôt), afin qu'un LLM retrouve le contexte d'un projet.
53. En tant qu'utilisateur, je veux que les leçons de l'usine et les idées de sites vivent dans le coffre, afin de les retrouver d'un projet à l'autre.
54. En tant qu'utilisateur, je veux que l'usine écrive le bloc de synthèse de fin de fonctionnalité dans la note du projet, afin que la mémoire se tienne à jour sans moi.
55. En tant que LLM, je veux que `~/.claude/CLAUDE.md` et l'`AGENTS.md` du projet disent où est le coffre et quoi y lire avant de commencer, afin de m'en servir sans consigne orale.

## Acceptance Criteria

1. Dans une fonctionnalité `Profile: light`, un ticket passe de `ready` à `done` par deux passages du développeur (red, puis green), sans revue par ticket. (US 5, 6)
2. Une fonctionnalité light dont tous les tickets sont `done` mène à une revue finale unique. Une revue `clean` termine la fonctionnalité. (US 6)
3. Une revue finale `blocking` mène à un ticket de correction ; une 2ᵉ revue `blocking` met la fonctionnalité en attente d'une décision humaine. (US 7, 8)
4. Un passage rouge est accepté quand chaque critère du ticket a au moins un test qui échoue, quelle que soit la cause de l'échec, y compris un import manquant. Un test couvre le critère que son nom ou sa docstring cite (`critère N`). Un critère sans test rouge est nommé dans le refus. (US 15, 16)
5. Un passage rouge est refusé quand la suite ne peut pas être lancée du tout (erreur de collecte globale). (US 15)
6. Un test de contrôle qui passe au commit rouge, sans marqueur, ne cause pas de refus si chaque critère a un test rouge. (US 16)
7. Un passage vert qui modifie, supprime ou renomme un test du commit rouge est refusé. (US 11)
8. Un passage qui modifie la configuration des contrôles est refusé. (US 12)
9. Un passage vert avec un test existant cassé ou un `make check` rouge est refusé. (US 13)
10. Une revue au format minimal (`Status:` et des lignes `- [blocking|minor] texte`) est lue sans catégorie ni marqueur `[tests]`. Une revue `clean` avec un défaut bloquant, ou `blocking` sans défaut bloquant, est refusée. (US 17)
11. Les gardes de squelette, de note d'architecture et de périmètre du plan n'existent plus, dans aucun profil. (US 15, 18)
12. Une fonctionnalité `Profile: full` garde ses phases (architecte, revue par ticket, revue de sécurité, acceptance, intégration), avec les mêmes gardes que le light. (US 18, 19)
13. Le `state.json` d'une fonctionnalité de kanban-agent écrit par la v1 est lu par la v2 sans erreur. (US 20)
14. Quand pytest-xdist est installé dans le projet, le garde lance la suite en parallèle et lit les mêmes résultats par identifiant de test qu'en série. (US 21)
15. Chaque `next`, `advance`, refus et revue ajoute une ligne à `docs/journal.md`, au format commun ; aucune ligne existante n'est modifiée. (US 22, 23, 25, 26)
16. `factory log "<note>"` ajoute une ligne de note au journal, avec l'outil et le modèle. (US 24)
17. La fin d'une fonctionnalité ajoute un bloc de synthèse de 5 lignes au journal. (US 27)
18. `factory claim` refuse un 2ᵉ orchestrateur tant que le verrou est tenu et actif ; il accepte après 30 minutes sans activité ; `--force` reprend le verrou et l'écrit au journal. (US 28, 29)
19. `factory next` affiche le détenteur du verrou, tout le journal, puis l'étape suivante. (US 30)
20. `factory init --site <nom>` pose un projet neuf (FastAPI et SQLite, React, Vite, TypeScript, shadcn/ui et Tailwind) ; `make check` y passe sans modification, tests Python et Vitest compris. (US 2, 32)
21. Le projet posé contient un Dockerfile, une route `/health` testée, un fichier `<site>.caddy`, la CI, le workflow de déploiement et un `AGENTS.md` avec les consignes d'orchestration et l'emplacement du coffre Obsidian. (US 31, 33, 55)
22. Le workflow de déploiement ne se déclenche que sur un push de `main` du dépôt lui-même, jamais pour une PR venue d'un fork. (US 42)
23. Un dépôt `Visibility: public` ne passe en public qu'après un scan de secrets vert sur tout l'historique ; un secret trouvé bloque le passage en public, pas le déploiement. (US 40, 41)
24. Le dépôt socle installe, pour chaque ligne de `sites.yml`, une clé bridée qui ne déploie que ce site, et un point d'entrée qui n'écrit que son `<site>.caddy`. (US 35, 36, 38, 39)
25. Un `<site>.caddy` invalide fait échouer le déploiement du site, et le Caddy partagé en marche garde sa configuration précédente. (US 39)
26. Deux sites tournent sur le même serveur, chacun sur son sous-domaine en HTTPS, derrière le Caddy partagé. (US 37, 43)
27. kanban-agent tourne derrière le Caddy partagé, sans Caddy dans son propre Compose. (US 43)
28. `factory stats` donne, pour une fonctionnalité, le temps entre le « oui » sur la maquette et le déploiement. (US 44)
29. La spec d'un site contient une section « Direction visuelle » de 5 lignes ; `factory next` refuse de passer à la maquette sans elle. (US 45)
30. Après la spec, `factory next` demande la maquette ; les tickets ne démarrent qu'après la validation de la spec, de la maquette et des tickets. (US 4, 46)
31. Une commande de l'usine produit les captures mobile (390 px) et bureau (1440 px) des pages principales, dans un dossier ignoré par git. (US 47, 49)
32. La revue finale contient une section interface (audit unslop) et une section accessibilité, jugées sur ces captures ; leurs défauts bloquants mènent au ticket de correction groupé. (US 49, 50)
33. La fin d'une fonctionnalité ajoute le bloc de synthèse à la note du projet dans le coffre Obsidian, et le crée s'il n'existe pas. Sans coffre configuré, l'usine le note au journal sans échouer. (US 52, 54)
34. Le coffre contient une note par projet, une note de leçons et une note d'idées, dans un dépôt git privé. (US 51, 53)

## Implementation Decisions

- **Construction** : à la main, en TDD, un commit red puis un commit green par ticket, `make check` vert à chaque ticket. Branche `feature/v2`, étiquette `v1` posée avant.
- **Machine à états** : le profil light retire la revue par ticket et ajoute la phase de fonctionnalité `final-review` (déjà amorcé par le ticket 51). Le blocage de la revue finale crée un ticket de correction, puis s'arrête au 2ᵉ blocage. Le format de `state.json` reste compatible avec la v1.
- **Gardes** : un seul module de gardes pour les deux profils. Le garde rouge juge par critère du ticket : au moins un test rouge par critère. Un test couvre le critère que son nom ou sa docstring cite (`critère N`), pour pytest comme pour Vitest. Le garde vert compare avec le commit rouge, la configuration et la suite existante, sans changement.
- **Revues** : un parseur minimal, `Status:` et lignes `- [blocking|minor] texte`. `factory stats` compte les défauts par revue au lieu des catégories. La revue finale a trois sections : code et sécurité, interface (skill `unslop`), accessibilité (WCAG AA). Le relecteur juge l'interface sur les captures Playwright.
- **Maquette** : une phase de fonctionnalité `mockup`, entre la spec et les tickets. Le développeur construit les pages React avec shadcn/ui et des données fictives, sans backend, en suivant la direction visuelle (skill `frontend-design`). L'usine produit les captures. Le « oui » de l'utilisateur sur la spec, la maquette et les tickets ouvre les tickets.
- **Agents** : `factory-developer` (sonnet) et `factory-reviewer` (opus) sur le chemin par défaut. Les autres agents restent pour le profil full seulement.
- **Journal** : `docs/journal.md`, en ajout seul. Les lignes automatiques sont écrites par la CLI ; `factory log` ajoute une note. L'outil et le modèle viennent d'options de la CLI ou de variables d'environnement, sinon `inconnu`. Une ligne pointe vers le commit ou la revue au lieu de recopier les détails.
- **Verrou** : un fichier de verrou par projet, hors de git, avec le détenteur et l'heure de la dernière activité. Chaque commande de l'usine renouvelle l'activité. Expiration à 30 minutes.
- **Orchestration multi-outils** : la CLI, le journal et le verrou forment le contrat commun. La skill `factory-run` se réduit à l'orchestration Claude Code ; les consignes générales vont dans l'`AGENTS.md` posé dans chaque projet.
- **Point de départ « site »** : une nouvelle option de `factory init`, dans la lignée de `--light`. Une seule pile : FastAPI et SQLite pour l'API ; React, Vite, TypeScript, shadcn/ui, Tailwind et Motion pour le front, construit en fichiers statiques servis par FastAPI sur la même origine. Tests : pytest et Vitest avec Testing Library. Playwright sert aux captures. La skill `frontend` existante donne les règles du front.
- **Déploiement** : le ticket 32 est repris et coupé en deux. Le dépôt socle (privé) porte cloud-init, le Caddy partagé et `sites.yml`. Le kit projet est posé par `init --site`. Les leçons de kanban-agent du ticket 32 restent valables.
- **Visibilité** : ligne `Visibility:` dans la spec du site. Le passage en public est une étape du workflow de déploiement, après un scan de secrets (gitleaks) de tout l'historique.
- **Mémoire** : un coffre Obsidian `agentic-factory`, dépôt git privé (`~/obsidian/agentic-factory`). Les LLM le lisent et l'écrivent comme des fichiers, sans plugin ni MCP. L'emplacement du coffre est une valeur de configuration de l'usine. Le journal du dépôt reste la source de l'état du travail ; la note du projet pointe vers lui. Le brain (`setup-brain`, `skill-manager`) est retiré ; `connect-tool` reste.

## Testing Decisions

- Un bon test ici vérifie un comportement visible de l'extérieur : sortie et code de retour de la CLI, commits créés, contenu du journal, fichiers posés. Jamais un détail interne.
- **Seam 1, la CLI `factory`** sur un projet git temporaire (`make_project`) : gardes, phases, journal, verrou, `next`, `stats`. C'est le seam principal, déjà utilisé par la plupart des tests du dépôt.
- **Seam 2, le projet posé par `init --site`** : on pose le projet dans un dossier temporaire et on y lance `make check`. Prior art : les tests de `init --light` (ticket 52).
- **Seam 3, les fichiers de déploiement** : invariants vérifiés sur les fichiers posés (déclencheur du workflow, clé bridée, droits d'écriture du point d'entrée, scan de secrets). Prior art : `tests/test_deploy.py` de kanban-agent.
- Les critères 25 à 27 (Caddy partagé réel, deux sites, migration de kanban-agent) se vérifient sur le serveur, par une procédure écrite et rejouable, pas par la suite de tests.
- Les tests de la v1 qui couvrent une garde ou une phase supprimée sont supprimés avec elle, dans le même ticket.

## Out of Scope

- La pile Jinja et HTMX (abandonnée).
- Plusieurs orchestrateurs en parallèle sur un même projet (verrou par ticket).
- Le brain du kit ai-sprint-skills (remplacé par Obsidian).
- La synchronisation du coffre par iCloud ou Obsidian Sync.
- La rétrospective par défaut (reste disponible sur demande).
- Les apps avec comptes, authentification ou paiement dans la cible de 2 heures (profil full).
- Un PaaS auto-hébergé (Coolify, Dokploy).
- Le choix du site pilote (plus tard).

## Further Notes

- Cible : environ 2 heures de travail de l'usine, du « oui » sur la maquette au HTTPS avec `/health` vert. C'est un objectif de rapidité mesuré par le journal, pas une limite. La spec, la direction visuelle et la maquette ne sont pas comptées. Achat de domaine et DNS hors budget.
- Mesures de départ (kanban-agent, 2026-12-04) : environ 30 minutes actives par ticket ; 50 passages refusés ; défauts bloquants des revues : 28 sur les tests, 9 bugs, 8 écarts à la spec.
- Source : grilling avec l'utilisateur du 2026-12-04, questions Q1 à Q50. Q38 à Q50 annulent la pile A par défaut (Q8, Q15, Q36) et l'abandon de toute mémoire hors projet (Q27).
