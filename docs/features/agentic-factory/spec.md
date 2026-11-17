# Spec : Agentic Factory — usine logicielle agentique locale

Status: approved

## Problem Statement

Je développe mes projets avec Claude Code, mais chaque session repart de mes consignes orales :

- rien ne garantit que les tests sont écrits avant le code, ni qu'ils ne sont pas affaiblis pour passer ;
- la relecture dépend de ce que je pense à demander, et un même Claude écrit, teste et relit son propre travail ;
- la documentation d'architecture, quand elle existe, devient fausse sans que personne ne s'en aperçoive ;
- une erreur corrigée aujourd'hui revient dans le projet suivant, car rien ne la retient ;
- les actions irréversibles (push, merge, déploiement) ne sont protégées que par ma vigilance ;
- mes outils (skills, contrat de pipeline) existent sur un seul Mac, sans historique ni sauvegarde, et le contrat cite des agents et un skill qui n'existent pas.

## Solution

Une **usine logicielle agentique** versionnée dans son propre dépôt et installée dans Claude Code sur mon poste. Pour chaque fonctionnalité de n'importe quel projet :

1. je conçois avec la session principale (grilling, spec) ;
2. un **architecte** écrit le plan et fixe les interfaces ;
3. pour chaque ticket, un **test writer** écrit des tests rouges, puis un **software engineer** passe au vert sans toucher aux tests ;
4. des **contrôles automatiques** (lint, types, invariants d'architecture, tests, secrets) bloquent tout travail incomplet ;
5. un **reviewer** (et un **security-reviewer** quand c'est justifié) juge ce que les machines ne savent pas juger ;
6. un **testeur d'acceptation** vérifie les critères de la spec de bout en bout ;
7. un **intégrateur** prépare le merge et met à jour l'architecture du projet ; je valide chaque action irréversible ;
8. une **rétrospective** transforme les défauts récurrents en règles, que je valide, et que tous les agents liront ensuite.

La session principale est l'orchestrateur : elle lance les agents, lit leurs rapports et fait avancer les tickets. Les règles sont appliquées par des mécanismes (hooks, vérifications Git), pas seulement par des consignes.

## User Stories

### Installation et portabilité

1. En tant que développeur, je veux que l'usine vive dans un dépôt Git dédié, afin d'avoir l'historique de ses évolutions et une sauvegarde hors de mon Mac.
2. En tant que développeur, je veux installer l'usine dans Claude Code par une seule commande, afin de la retrouver sur un nouveau poste avec un clone et cette commande.
3. En tant que développeur, je veux que l'installation crée des liens vers le dépôt plutôt que des copies, afin qu'une modification de l'usine soit active immédiatement.
4. En tant que développeur, je veux que l'installation ne touche qu'aux éléments de l'usine, afin de ne jamais écraser les skills synchronisés par l'application Claude ni mes autres fichiers.
5. En tant que développeur, je veux que l'installation sauvegarde tout élément existant qu'elle remplace, afin de pouvoir revenir en arrière.
6. En tant que développeur, je veux que l'installation puisse être relancée sans effet de bord, afin de la rejouer après chaque mise à jour.
7. En tant que développeur, je veux que mes transcriptions, ma mémoire personnelle et mes secrets ne puissent jamais entrer dans le dépôt de l'usine, afin de pouvoir le rendre public un jour sans risque.
8. En tant que développeur, je veux que les licences des skills réutilisés soient conservées, afin de respecter leurs auteurs.

### Démarrage d'un projet

9. En tant que développeur, je veux une commande qui prépare un projet pour l'usine (gabarits de documentation, standards, ticket 00), afin de démarrer un nouveau projet sans travail manuel.
10. En tant que développeur, je veux qu'un ticket 00 « socle » mette en place l'outillage (commande de contrôle, lint, types, tests, invariants, secrets, CI, squelette des dossiers), afin que les autres tickets puissent être testés dès le premier.
11. En tant que développeur, je veux qu'un projet existant reçoive d'abord un passage « documenter l'existant » de l'architecte, afin que les agents connaissent le code déjà présent.

### Documentation d'architecture

12. En tant qu'agent, je veux lire au démarrage un document d'architecture de projet court qui décrit le système actuel (vue d'ensemble, modules, invariants, flux, données, sécurité, tests, décisions, limites, journal), afin de travailler sans relire tout le code.
13. En tant qu'agent, je veux un document d'architecture par fonctionnalité (lien vers la spec, plan, interfaces, seams, menaces, changements d'architecture, questions ouvertes), afin de connaître le plan des travaux.
14. En tant que développeur, je veux que l'architecte fixe les interfaces publiques avant tout test, afin que le test writer et le software engineer parlent la même langue.
15. En tant que développeur, je veux que le software engineer documente dans chaque ticket ce qu'il a changé dans l'architecture, afin que la documentation suive le code.
16. En tant que développeur, je veux que le reviewer signale tout écart entre le code et la documentation d'architecture, afin d'éviter la dérive documentaire.
17. En tant que développeur, je veux que l'intégrateur reporte les changements dans le document de projet au merge, afin que ce document décrive toujours ce qui est intégré.

### Contrôles automatiques et non-régression

18. En tant que développeur, je veux une seule commande de contrôle qui enchaîne lint, types, invariants d'architecture, tests et détection de secrets, du plus rapide au plus lent, afin que « vert chez moi » veuille dire « vert en CI ».
19. En tant que développeur, je veux pouvoir lancer séparément la partie « lint » et la partie « tests », afin d'adapter le contrôle à l'agent qui travaille.
20. En tant que développeur, je veux que la CI rejoue exactement cette commande à chaque push, afin d'avoir un filet final et un badge visible.
21. En tant que développeur, je veux que toute la suite de tests tourne à chaque ticket, afin de détecter immédiatement une régression.
22. En tant que développeur, je veux qu'un bug soit toujours reproduit par un test de régression avant d'être corrigé, afin qu'il ne revienne jamais.
23. En tant que développeur, je veux que les scénarios d'acceptation validés rejoignent une liste de non-régression, afin de les rejouer aux fonctionnalités suivantes.
24. En tant que développeur, je veux un smoke test après chaque déploiement, afin de détecter un déploiement raté.
25. En tant que développeur, je veux qu'aucun seuil de couverture ne soit imposé, afin que les agents n'écrivent pas de tests creux pour atteindre un chiffre.

### TDD à deux agents

26. En tant que développeur, je veux qu'un test writer écrive les tests d'un ticket à partir de la spec et des interfaces, sans voir l'implémentation, afin que les tests vérifient le comportement attendu et non le code écrit.
27. En tant que développeur, je veux que le test writer crée le squelette des interfaces, afin que les tests échouent sur leurs assertions et non sur un import.
28. En tant que développeur, je veux qu'après le passage du test writer sur un ticket, les tests existants (tickets précédents) restent verts et les tests ajoutés ou modifiés pour ce ticket soient rouges, uniquement sur une assertion ou un `NotImplementedError` (jamais sur une erreur de syntaxe, d'import ou de typage), afin qu'aucun test ne passe sans code et qu'aucune régression ne soit introduite par les tests.
29. En tant que développeur, je veux que le software engineer itère jusqu'au vert sans jamais modifier un test, et que ce soit vérifié mécaniquement par le script de garde-fou, afin d'empêcher qu'un test soit affaibli pour passer.
30. En tant que développeur, je veux que mon historique montre pour chaque ticket un commit rouge puis un commit vert, créés par le script de garde-fou et jamais par un agent, afin de prouver ma pratique du TDD avec un historique infalsifiable.
31. En tant que développeur, je veux qu'un software engineer qui juge un test faux rende un rapport « blocked » au lieu de le contourner, afin que la décision me revienne.
32. En tant que développeur, je veux une limite d'itérations par ticket, afin qu'aucune boucle ne consomme mon budget indéfiniment.
33. En tant que développeur, je veux que seules les modifications du test writer touchent aux tests, dans un commit séparé, y compris après une critique du reviewer, afin que l'indépendance des tests soit préservée.

### Agents

34. En tant que développeur, je veux sept agents globaux (architecte, test writer, software engineer, reviewer, security-reviewer, testeur d'acceptation, intégrateur), chacun avec ses consignes, ses outils et son modèle, afin que chaque rôle soit spécialisé.
35. En tant que développeur, je veux que le modèle le plus puissant soit réservé aux rôles à fort impact et faible volume (architecte, reviewers), afin de maîtriser mes quotas.
36. En tant que développeur, je veux que les agents en lecture seule n'aient pas d'outil d'écriture et que l'arbre Git soit vérifié propre après leur passage, afin qu'ils ne puissent pas « corriger discrètement ».
37. En tant que développeur, je veux que le test writer ne modifie que des fichiers de test et les fichiers de squelette déclarés dans l'architecture de la fonctionnalité, et que toute fonction ou méthode qu'il ajoute ou modifie dans le code source n'ait pour corps qu'une docstring éventuelle suivie de `...` ou de `raise NotImplementedError`, vérifié par analyse syntaxique, afin qu'il ne puisse pas écrire l'implémentation.
38. En tant que développeur, je veux que chaque agent rende le rapport défini par le contrat (résultat, fichiers écrits, résumé, questions ouvertes), afin que l'orchestrateur décide de la suite sans relire tout leur travail.
39. En tant que développeur, je veux que chaque garde-fou de fin d'agent soit un script déterministe propre à l'agent (test writer : lint vert, anciens tests verts, nouveaux tests rouges ; software engineer : tout vert), appelé à la fois par le hook de fin de subagent et par l'orchestrateur avant toute transition de ticket, afin que la règle soit garantie sans dépendre du format interne d'une version de Claude Code.
40. En tant que développeur, je veux qu'aucun agent ne puisse pousser, fusionner sur la branche principale ou déployer sans ma validation, afin que les actions irréversibles restent sous mon contrôle.
41. En tant que développeur, je veux que les agents soient génériques et lisent les règles propres au projet dans le dépôt du projet, afin que la même usine serve à tous mes projets.

### Review

42. En tant que développeur, je veux qu'un reviewer juge chaque ticket une fois les contrôles verts (standards, invariants, spec, qualité des tests, concordance avec l'architecture), afin de concentrer le jugement sur ce que les machines ne vérifient pas.
43. En tant que développeur, je veux qu'un security-reviewer relise chaque ticket marqué « frontière de sécurité » par l'architecte, afin de payer une revue de sécurité seulement quand elle est justifiée.
44. En tant que développeur, je veux qu'un security-reviewer relise toujours le diff complet d'une fonctionnalité avant intégration, afin qu'aucune faille ne passe entre deux tickets.
45. En tant que développeur, je veux une grille de sévérité de sécurité partagée, afin que « bloquant » ait le même sens à chaque revue.
46. En tant que développeur, je veux au plus deux cycles review → correction par ticket, afin d'éviter les allers-retours sans fin.
47. En tant que développeur, je veux que chaque cycle de review soit enregistré dans un fichier nommé par ticket et par cycle, afin de garder un historique lisible et exploitable par la rétrospective.

### Acceptation et intégration

48. En tant que développeur, je veux que le testeur d'acceptation vérifie une fois par fonctionnalité chaque critère de la spec en conditions réelles, afin de valider ce que l'utilisateur verra.
49. En tant que développeur, je veux que l'intégrateur ne propose un merge que si la CI est verte, afin que la branche principale reste toujours saine.

### Mémoire et rétrospective

50. En tant que développeur, je veux des standards d'usine (valables pour tous mes projets) et des standards de projet (propres à un dépôt), avec des règles « hard » et « soft », afin que chaque règle vive au bon niveau.
51. En tant que développeur, je veux que chaque règle indique pourquoi elle existe, comment l'appliquer et sa source, afin de pouvoir la comprendre et la retirer un jour.
52. En tant que développeur, je veux une rétrospective en fin de fonctionnalité qui propose une règle pour chaque défaut apparu au moins deux fois, afin qu'une erreur corrigée ne revienne plus.
53. En tant que développeur, je veux valider, modifier ou refuser chaque règle proposée, afin d'empêcher qu'une mauvaise règle empoisonne la mémoire de tous les agents.
54. En tant que développeur, je veux que la rétrospective propose aussi de retirer les règles obsolètes et que les fichiers de standards restent courts, afin que la mémoire reste efficace.
55. En tant que développeur, je veux suivre le nombre de défauts bloquants par catégorie d'une fonctionnalité à l'autre, afin de mesurer que l'usine apprend.

### Pilotage

56. En tant que développeur, je veux que l'état de l'usine soit porté par les statuts des tickets, afin de savoir à tout moment ce qui est prêt, en cours, bloqué ou terminé.
57. En tant que développeur, je veux une branche par fonctionnalité et des tickets traités l'un après l'autre, afin de garder un historique simple et de tout comprendre.
58. En tant que développeur, je veux que les subagents travaillent uniquement dans l'arbre de travail et ne fassent jamais de commit ni de réécriture de commit, afin qu'aucun agent ne puisse masquer une modification interdite dans l'historique.
59. En tant que développeur, je veux que la phase de design (fonctionnalités avec interface) soit menée par la session principale avec un skill dédié, ou marquée « skipped », afin de ne pas ajouter un huitième agent.
60. En tant que développeur, je veux qu'un ticket n'avance que par une commande unique qui vérifie, commite et change son statut, afin que la règle ne dépende pas de la vigilance de l'orchestrateur.
61. En tant que développeur, je veux que l'état Git soit photographié avant chaque passage d'agent et comparé après, afin qu'aucun `reset`, `stash` ou changement de branche ne fasse disparaître une modification avant sa vérification.
62. En tant que développeur, je veux qu'un test légitimement vert d'avance soit possible seulement avec un marqueur justifié et validé en review, afin de ne pas bloquer les tests de non-régression sans affaiblir la règle du rouge.

## Acceptance Criteria

1. Sur un poste où Claude Code est installé, un clone du dépôt suivi de la commande d'installation rend les agents et skills de l'usine disponibles dans Claude Code (stories 1, 2).
2. Les éléments installés sont des liens vers le dépôt ; une modification dans le dépôt est visible par Claude Code sans réinstallation (story 3).
3. L'installation ne modifie ni les skills synchronisés par l'application Claude, ni les transcriptions, ni la mémoire personnelle ; tout élément remplacé est sauvegardé ; une seconde exécution ne change rien (stories 4, 5, 6).
4. Le dépôt contient une règle d'exclusion et un contrôle de secrets qui empêchent d'y ajouter transcriptions, mémoire personnelle ou secrets ; les licences des skills réutilisés sont présentes (stories 7, 8).
5. Dans un dossier de projet, la commande de préparation crée les gabarits (architecture de projet, standards de projet, consignes projet) et un ticket 00 « socle » (stories 9, 10).
6. Après le ticket 00, la commande de contrôle d'un projet exécute dans l'ordre lint, types, invariants d'architecture, tests et détection de secrets, et échoue à la première porte rouge ; ses parties « lint » et « tests » sont lançables seules ; la CI exécute la même commande (stories 18, 19, 20).
7. Les gabarits d'architecture contiennent exactement les sections convenues (10 pour le projet, 6 pour la fonctionnalité) (stories 12, 13).
8. Un ticket produit par l'usine présente un commit de tests rouges suivi d'un commit vert ; au commit rouge, les tests des tickets précédents passent et les tests du ticket échouent uniquement sur une assertion ou un `NotImplementedError` (stories 26, 27, 28, 30).
9. Si le software engineer modifie un fichier de test, la vérification post-passage le détecte et le ticket est bloqué (story 29).
10. Si le test writer modifie un fichier hors tests et squelettes déclarés, ou écrit dans un squelette une fonction ou méthode dont le corps n'est pas une docstring éventuelle suivie de `...` ou de `raise NotImplementedError`, la vérification post-passage le détecte (story 37).
11. Si un agent en lecture seule (reviewer, security-reviewer, testeur) laisse un fichier modifié, la vérification post-passage le détecte (story 36).
12. Le garde-fou du software engineer refuse la fin de son passage tant que la commande de contrôle est rouge ; celui du test writer la refuse si le lint est rouge, si un ancien test échoue, si un nouveau test passe, ou si un nouveau test échoue pour une autre raison qu'une assertion ou un `NotImplementedError` ; le même script donne le même verdict qu'il soit appelé par le hook ou par l'orchestrateur (story 39).
13. Un test writer dont un test du ticket passe sans implémentation ne peut pas rendre « done » (story 28).
14. Au-delà de la limite d'itérations ou de deux cycles de review, le ticket passe « blocked » (stories 32, 46).
15. Chaque agent rend un rapport au format du contrat (story 38).
16. Aucun agent n'exécute de push, de merge sur la branche principale ni de déploiement sans une confirmation explicite de ma part (story 40).
17. Les définitions d'agents ne contiennent aucune règle propre à un projet ; chacune indique de lire les standards de l'usine puis ceux du projet, et l'architecture du projet (stories 41, 50).
18. Chaque ticket porte un marqueur « frontière de sécurité » ; le security-reviewer est lancé pour chaque ticket marqué et une fois en fin de fonctionnalité (stories 43, 44).
19. Le skill de grille de sévérité de sécurité existe et est référencé par le security-reviewer (story 45).
20. Les reviews sont enregistrées sous un nom « ticket-cycle », plus un fichier de revue de sécurité finale (story 47).
21. L'intégrateur refuse de proposer un merge si la CI n'est pas verte, et met à jour l'architecture de projet et son journal au merge (stories 17, 49).
22. Une rétrospective produit une liste de règles proposées (défauts apparus au moins deux fois) et de règles à retirer ; aucune n'est écrite sans ma validation ; chaque règle écrite a le format convenu (stories 51, 52, 53, 54).
23. Les fichiers de standards restent sous 100 lignes chacun (story 54).
24. Les reviews permettent de compter les défauts bloquants par catégorie et par fonctionnalité (story 55).
25. Les statuts des tickets reflètent à tout moment l'état réel du travail (story 56).
26. Sur un petit projet d'essai, une fonctionnalité complète traverse toutes les phases, et chaque garde-fou des critères 9 à 14 et 27 a été vu se déclencher au moins une fois lors d'un essai volontaire de contournement.
27. Si un subagent crée, modifie ou réécrit un commit, le garde-fou le détecte et le ticket est bloqué ; les commits rouge et vert sont créés par le script de garde-fou après validation, et identifient l'agent dont ils enregistrent le travail (stories 30, 58).
28. Une fonctionnalité sans interface a sa phase de design marquée « skipped » ; une fonctionnalité avec interface produit un document de design rédigé par la session principale ; aucun agent « designer » n'existe (story 59).
29. Le statut d'un ticket ne change que par la commande « faire avancer le ticket » ; une modification manuelle de statut est détectée par cette commande au passage suivant (story 60).
30. Un `reset`, un changement de branche ou un `stash` effectué par un agent pendant son passage est détecté par le garde-fou (story 61).
31. Un nouveau test vert d'avance est refusé, sauf s'il porte le marqueur justifié ; le reviewer signale tout marqueur non justifié (story 62).
32. Un champ de modèle, une énumération ou une constante ajoutés par le test writer dans un squelette sont refusés par le garde-fou (story 37).
33. Chaque commit créé par le script indique l'agent, le ticket et la phase (story 30).

## Implementation Decisions

### Emplacements

| Emplacement | Rôle |
|---|---|
| Dépôt GitHub privé (public une fois stabilisé et relu) | Référence et sauvegarde |
| Clone local dans `~/dev/agentic-factory` | Là où l'usine est modifiée et commitée |
| Dossier de configuration de Claude Code (`~/.claude`) | Là où Claude Code lit l'usine, via des liens |
| Dépôt de chaque projet | Mémoire du projet : architecture, standards, ADR, specs, tickets, reviews |

### Contenu du dépôt de l'usine

- les définitions des agents ;
- les skills : ceux existants (grilling, to-spec, to-tickets, tdd, domain-modeling, codebase-design, prototype, authoring-skills, writing-for-agents), le nouveau skill de grille de sécurité et le nouveau skill de préparation de projet ;
- le contrat de pipeline, mis à jour ;
- les standards de l'usine ;
- les gabarits (architecture de projet, architecture de fonctionnalité, standards de projet, consignes projet, ticket 00, configuration CI) ;
- les scripts de vérification post-passage et les hooks ;
- le script d'installation ;
- la documentation de l'usine (README, architecture de l'usine).

### Installation

- Liens **élément par élément** (chaque agent, chaque skill de l'usine, le contrat), jamais un remplacement du dossier `skills/` entier, qui contient aussi des skills synchronisés par l'application Claude.
- Sauvegarde horodatée de tout élément existant remplacé. Idempotente.
- Ne touche jamais aux transcriptions, à la mémoire personnelle ni aux identifiants. Les garde-fous de `settings.json` pourront être versionnés après relecture (décision au moment de l'installation).

### Phases du cycle (contrat mis à jour)

```
# prototype : enchaînement des phases
1  Spec            session principale (grilling, to-spec)          → spec.md approuvée par moi
2  Architecture    architecte                                       → architecture.md (fonctionnalité) + interfaces
   Tickets         session principale (to-tickets)                  → tickets/, marqueur « frontière de sécurité »
3  Design          session principale + skill design (si interface) → design.md ou « skipped »
4  Par ticket :    test writer   → squelette + tests ; garde-fou → commit rouge (créé par le script)
                   software eng. → code, changements d'architecture ; garde-fou → commit vert (créé par le script)
                   reviewer      → reviews/<ticket>-<cycle>.md       (≤ 2 cycles)
                   security-rev. → si marqueur
5  Fonctionnalité  security-reviewer (diff complet)                → reviews/final-security.md
6  Acceptation     testeur d'acceptation                           → qa-report.md
   Intégration     intégrateur (merge et push validés par moi)      → architecture de projet + journal
7  Rétrospective   session principale + moi                         → règles validées dans les standards
```

Premier passage sur un projet existant : « documenter l'existant » par l'architecte avant la première fonctionnalité.

### Agents

| Agent | Outils | Modèle |
|---|---|---|
| Architecte | lecture, écriture de documents | le plus puissant |
| Test writer | lecture, écriture, shell | intermédiaire |
| Software engineer | lecture, écriture, shell | intermédiaire |
| Reviewer | lecture, shell (sans écriture) | le plus puissant |
| Security-reviewer | lecture, shell (sans écriture) | le plus puissant |
| Testeur d'acceptation | lecture, shell, navigateur quand il y a une interface (sans écriture) | intermédiaire |
| Intégrateur | lecture, édition, shell | intermédiaire |

- **Sept agents**, pas de designer : la phase de design est menée par la session principale avec un skill dédié.
- La session principale est l'orchestrateur. Claude Code permet par défaut à un subagent d'en lancer d'autres ; l'usine l'interdit en retirant l'outil de lancement d'agents à chacun de ses agents, pour que seule la session principale orchestre.
- **Aucun subagent ne commite** : ils ne travaillent que dans l'arbre de travail ; `git commit`, `--amend` et toute réécriture d'historique leur sont interdits par leurs consignes et détectés par le garde-fou.
- Les agents sans écriture renvoient leurs constats dans leur rapport ; l'orchestrateur écrit les fichiers de review et de QA.
- Chaque agent lit au démarrage : standards de l'usine, standards du projet, architecture du projet, puis les documents de sa phase.
- La liste d'outils limite le **type** d'action ; les vérifications post-passage limitent le **lieu** : arbre propre (agents en lecture seule), uniquement tests et squelette (test writer), aucun test modifié depuis le commit rouge (software engineer).
- Format exact des définitions d'agents vérifié avec le validateur du skill `authoring-skills` à l'écriture.

### Contrôles d'un projet (posés par le ticket 00)

- Cinq portes, de la plus rapide à la plus lente : formatage et lint, types, invariants d'architecture (contrats d'imports), tests, détection de secrets.
- Une commande de contrôle unique, avec deux sous-parties « lint » et « tests ». Mêmes commandes en local, dans les hooks et en CI.
- Les outils sont choisis par projet selon le langage ; pour un projet Python : ruff, mypy, import-linter, pytest, gitleaks.

### Garde-fous de fin d'agent

- Chaque garde-fou est un **script déterministe** propre à l'agent, appelé par le hook de fin de subagent **et** par l'orchestrateur avant toute transition de ticket. Le hook donne un retour immédiat à l'agent ; l'appel par l'orchestrateur garantit la règle même si le format des hooks change d'une version de Claude Code à l'autre.
- Le script examine les modifications par rapport à `HEAD` (fichiers suivis et non suivis), valide les règles de l'agent puis, en cas de succès, **crée lui-même le commit** correspondant.
- **Test writer** :
  - lint vert ;
  - tests existants (inchangés) verts ;
  - tests ajoutés ou modifiés rouges, uniquement sur une assertion ou un `NotImplementedError` ;
  - fichiers modifiés limités aux tests et aux squelettes déclarés ;
  - squelettes vérifiés par analyse syntaxique : toute fonction ou méthode ajoutée ou modifiée n'a pour corps qu'une docstring éventuelle suivie de `...` ou de `raise NotImplementedError` ;
  - succès → commit rouge.
- **Software engineer** : commande de contrôle entièrement verte ; aucun fichier de test modifié depuis le commit rouge ; succès → commit vert.
- **Agents en lecture seule** : arbre de travail inchangé.
- **Tous** : aucun commit créé ou réécrit pendant le passage.

### Squelettes

- L'architecture de la fonctionnalité déclare la liste des fichiers de squelette du code source autorisés pour le test writer.
- La vérification par analyse syntaxique est propre à Python ; les autres langages auront leur équivalent quand un projet en aura besoin.

### Règles mécaniques complémentaires (validées le 2026-11-17)

1. **Une seule commande pour faire avancer un ticket** : elle exécute le garde-fou de l'agent, crée le commit et met à jour le statut du ticket. Un statut ne change que par cette commande, ce qui garantit la règle même si l'orchestrateur, lui-même un LLM, oubliait une vérification.
2. **Instantané avant passage** : avant de lancer un agent, l'orchestrateur enregistre `HEAD`, la branche courante et la pile de stash ; le garde-fou vérifie qu'ils sont inchangés après le passage (aucun commit, `reset`, `checkout` de branche ni `stash`).
3. **Repérage des nouveaux tests, test par test** : le garde-fou compare la liste des tests (identifiants pytest) et leur contenu avant et après le passage. Seuls les tests nouveaux ou dont le corps a changé doivent être rouges ; tous les autres doivent rester verts.
4. **Contenu autorisé d'un squelette** : fonctions et méthodes à corps squelette, classes d'erreur vides, classes ne contenant que des méthodes squelettes, imports nécessaires aux signatures. Interdits au test writer : champs de modèles de données, énumérations, constantes et instructions au niveau du module, parce qu'ils constituent souvent l'implémentation.
5. **Tests verts d'avance** : un nouveau test peut être vert dès son écriture (caractérisation, non-régression d'un comportement existant) seulement s'il porte un marqueur explicite avec une justification ; le reviewer valide chaque marqueur.
6. **Déclaration lisible par machine** : l'architecture de la fonctionnalité contient, dans un bloc au format fixe, la liste des fichiers de squelette autorisés ; le garde-fou lit ce bloc.
7. **Skill de design** : les skills de design externes à l'usine sont déclarés comme prérequis dans le README ; un skill de design propre à l'usine pourra les remplacer.
8. **Traçabilité des commits** : le message de chaque commit créé par le script indique l'agent, le ticket et la phase (rouge ou vert) dans des lignes de pied de message.

### Review

- `reviewer` à chaque ticket : standards, invariants, conformité à la spec, qualité des tests, concordance code ↔ architecture.
- `security-reviewer` : tickets marqués par l'architecte, et diff complet en fin de fonctionnalité. Grille de sévérité dans un skill dédié.
- Fichier de review à deux sections : « Standards et spec », « Sécurité ». Défaut bloquant = bug, violation d'une règle « hard », exigence de spec manquante ou fausse, ou défaut bloquant selon la grille de sécurité.
- Les critiques visant les tests reviennent au test writer (nouveau commit rouge), puis au software engineer.

### Mémoire

- Standards de l'usine dans le dépôt de l'usine ; standards du projet dans le dépôt du projet. Moins de 100 lignes chacun.
- Format d'une règle :

```markdown
# prototype : format d'une règle
### R-007 — Aucun SQL dans les adaptateurs   [hard]
**Pourquoi :** …
**Comment l'appliquer :** …
**Source :** reviews 02 et 04 de <fonctionnalité>, validée le <date>.
```

- La rétrospective relit les reviews de la fonctionnalité, propose une règle par défaut apparu au moins deux fois, propose les règles à retirer, et attend ma décision pour chacune.
- Ma mémoire personnelle Claude Code reste hors de l'usine ; les préférences durables pourront rejoindre des consignes globales versionnées.

### Branches

- Une branche par fonctionnalité, tickets séquentiels.
- Worktrees et parallélisme reportés.

## Testing Decisions

- **Ce qu'est un bon test ici** : il vérifie qu'un garde-fou se déclenche ou qu'un livrable a la forme attendue, observé de l'extérieur (code de sortie, fichiers produits, état Git), jamais la rédaction interne d'une consigne.
- **Seam 1 — scripts de l'usine** (installation, vérifications post-passage, hooks) : testés automatiquement sur des dépôts Git et des dossiers de configuration temporaires. Exemples : un test modifié après le commit rouge → détecté ; un fichier modifié par un agent en lecture seule → détecté ; installation relancée → aucun changement ; skills synchronisés intacts.
- **Seam 2 — définitions d'agents et skills** : passées au validateur du skill `authoring-skills`.
- **Seam 3 — projet d'essai** : une petite bibliothèque traverse tout le cycle ; on tente volontairement de contourner chaque garde-fou (modifier un test, écrire depuis un reviewer, rendre un test vert d'avance, terminer avec un contrôle rouge) et on constate le blocage. Un garde-fou jamais vu se déclencher est considéré comme non testé.
- **Prior art** : aucun ; ce dépôt pose la convention.

## Out of Scope

- Parallélisme et worktrees.
- Réentraînement de modèle : la boucle de retour humain est en contexte (règles écrites), pas du RLHF.
- Seuil de couverture de tests.
- Publication publique du dépôt (après stabilisation et relecture).
- Versionnement de la mémoire personnelle et des transcriptions : jamais.
- Outillage de contrôle pour d'autres langages que Python (ajouté au premier projet qui le demande).
- Déploiement automatisé (le smoke test est prévu, le pipeline de déploiement non).

## Further Notes

- **Mapping avec le contrat actuel** : `qa-verifier` devient le testeur d'acceptation, `code-reviewer` et `spec-reviewer` fusionnent en `reviewer`, `implementer` devient le software engineer. Les noms définitifs sont fixés dans l'architecture de l'usine.
- **Premier usage réel** : l'étape 1 du Kanban agentique (`agent-hetzner`), après le projet d'essai.
- **Parallèle à exploiter en entretien** : l'usine applique les mêmes principes que le Kanban agentique (orchestrateur qui applique les transitions, rapports structurés, relecteur sans écriture, limite d'allers-retours, règles portées par la mécanique plutôt que par les consignes).
- **Sept agents, pas six** : la discussion parlait de six rôles avant la décision de séparer la revue de sécurité ; le security-reviewer est un septième agent.
- Les décisions de relecture du 2026-11-17 sont intégrées dans *Implementation Decisions* (« Règles mécaniques complémentaires »). Elles pourront être révisées à l'usage.
