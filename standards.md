# Standards de l'usine

Règles communes à tous les projets construits par l'usine. Chaque agent les lit au démarrage, avant les standards du projet. Moins de 100 lignes : une règle n'entre qu'avec l'accord de l'utilisateur, à la rétrospective.

### F-001 — Un bug = un test de régression d'abord   [hard]
**Pourquoi :** un bug corrigé sans test revient ; le test prouve la correction et la garde.
**Comment l'appliquer :** le test qui reproduit le bug est écrit et commité rouge avant le correctif, à l'étape « tests » du développeur.
**Source :** spec agentic-factory, conception du 2026-11-17.

### F-002 — Ne jamais affaiblir un test   [hard]
**Pourquoi :** un test assoupli pour passer ne protège plus rien, et le cycle rouge → vert perd son sens.
**Comment l'appliquer :** pas d'assertion retirée ou relâchée, pas de `skip`, pas de test supprimé pour rendre vert. Un test faux se corrige en phase `tests-fix`, sur demande d'une review.
**Source :** spec agentic-factory, conception du 2026-11-17.

### F-003 — Pas de seuil de couverture   [soft]
**Pourquoi :** un pourcentage pousse à des tests qui exécutent le code sans rien vérifier.
**Comment l'appliquer :** le reviewer juge si chaque critère d'acceptation et chaque cas limite est vérifié ; aucun outil ne bloque sur un taux.
**Source :** spec agentic-factory, conception du 2026-11-17.

### F-004 — Tester le comportement observable, par les seams de l'architecture   [hard]
**Pourquoi :** un test lié aux détails internes casse à chaque refactorisation et ne dit rien du besoin.
**Comment l'appliquer :** les tests passent par les interfaces publiques nommées dans « Seams under test » ; pas de test de fonction privée.
**Source :** skill tdd ; spec agentic-factory.

### F-005 — Aucun commit par un agent   [hard]
**Pourquoi :** le commit est la preuve que le garde-fou a validé le passage ; un agent qui commite efface cette preuve.
**Comment l'appliquer :** les agents laissent leur travail dans l'arbre ; seul `factory advance` commite.
**Source :** règles mécaniques de la spec, validées le 2026-11-17.

### F-006 — Cœur pur, adaptateurs minces   [hard]
**Pourquoi :** un cœur sans entrée-sortie se teste vite et sans mock ; les adaptateurs restent remplaçables.
**Comment l'appliquer :** la logique métier n'importe ni réseau, ni fichier, ni processus ; un contrat d'imports le vérifie.
**Source :** architecture agentic-factory (architecture hexagonale).

### F-007 — L'identité vient de la connexion, jamais d'un argument   [hard]
**Pourquoi :** un identifiant passé en paramètre peut être choisi par l'appelant, donc usurpé.
**Comment l'appliquer :** l'utilisateur ou l'agent courant est déduit du jeton, de la session ou du processus, jamais d'un champ de requête.
**Source :** spec du Kanban agentique, 2026-11-17.

### F-008 — Aucun secret dans le dépôt   [hard]
**Pourquoi :** un secret commité reste dans l'historique et doit être révoqué.
**Comment l'appliquer :** secrets dans `.env` ignoré par Git ; gitleaks fait partie de `make check`.
**Source :** spec agentic-factory.

### F-009 — L'architecture suit le code   [hard]
**Pourquoi :** une architecture périmée induit en erreur chaque agent qui la lit au démarrage.
**Comment l'appliquer :** tout écart entre le code et `architecture.md` est noté dans sa section « Changements d'architecture » dans le même commit.
**Source :** conception du 2026-11-17 (workflow du software engineer, devenu l'étape « code » du développeur).

### F-010 — Un test vert d'avance est justifié   [hard]
**Pourquoi :** un nouveau test vert ne prouve pas qu'il teste quelque chose.
**Comment l'appliquer :** marqueur `factory_green_ok(reason=...)` obligatoire ; le reviewer valide la raison.
**Source :** règles mécaniques de la spec, règle 5.

### F-011 — Les tests rouges sont déjà formatés   [hard]
**Pourquoi :** un test rouge non formaté oblige l'ingénieur à choisir entre toucher un test protégé et affaiblir la configuration du formateur.
**Comment l'appliquer :** à l'étape « tests », le développeur lance le formateur du projet (`make format`) sur ses tests avant de rendre la main ; le commit rouge passe `ruff format --check`.
**Source :** rétrospective du socle de kanban-agent, 2026-11-17 (ticket 00, line-length passée à 105).

### F-012 — Toucher une porte de contrôle, c'est un ticket tooling   [hard]
**Pourquoi :** le garde-fou refuse tout changement de configuration des contrôles dans un ticket `code` ; un ticket mal typé brûle des tentatives pour rien.
**Comment l'appliquer :** tout ticket qui modifie `.gitleaks.toml`, une section `[tool.*]`, une dépendance (`pyproject.toml`, `requirements.txt`, `uv.lock`, `package.json` et son verrou), la configuration d'un front (`eslint.config.*`, `tsconfig*.json`, `vite.config.*`, `vitest.config.*`), le Makefile ou la CI est `Kind: tooling`, même s'il contient aussi un correctif de code ; cela vaut pour l'architecte, `to-tickets` et l'orchestrateur sur `needs-ticket`.
**Source :** rétrospective du socle de kanban-agent, 2026-11-17 (ticket 02, passage refusé).

### F-013 — La section « Menaces » n'est jamais vide   [hard]
**Pourquoi :** sans modèle de menaces propre à la fonctionnalité, la sécurité finale n'a rien pour juger le diff, et « pas de menace » ne se distingue plus de « pas regardé ».
**Comment l'appliquer :** l'architecte remplit « Menaces » dans l'architecture de chaque fonctionnalité ; au minimum, une ligne : « aucune frontière de confiance franchie ; le modèle du projet s'applique ».
**Source :** rétrospective du socle de kanban-agent, 2026-11-17 (signalé deux fois par la sécurité finale et une fois par l'acceptation).

### F-014 — Un refus se teste aussi par l'entrée exposée   [hard]
**Pourquoi :** un adaptateur (API, outil MCP, CLI) peut convertir une valeur avant le cœur ; des tests du cœur verts ne prouvent pas que la vraie porte d'entrée refuse.
**Comment l'appliquer :** tout critère qui refuse une entrée a au moins un test qui passe par l'entrée exposée de la fonctionnalité, en plus du test du cœur ; l'architecte nomme ce seam dans le ticket.
**Source :** rétrospective du durcissement de kanban-agent, 2026-11-18 (revue 02-3 : le SDK MCP convertissait `True` en `1.0`).

### F-015 — Un test rouge qui attend un refus échoue sur une assertion   [hard]
**Pourquoi :** `pytest.raises` échoue sur `Failed`, que le garde-fou refuse comme raison rouge ; chaque test réécrit coûte une tentative.
**Comment l'appliquer :** pour attendre une exception dans un test rouge, le développeur utilise un `try/except` suivi d'un `raise AssertionError(...)`, ou un petit helper qui fait de même ; pas de `pytest.raises` dans un test rouge.
**Source :** rétrospective du durcissement de kanban-agent, 2026-11-18 (2 refus au ticket 02).

### F-016 — Un test prouve le chemin qu'il nomme   [hard]
**Pourquoi :** un test de refus, d'erreur ou de correctif qui reste vert quand on retire le code qu'il protège ne protège rien ; 7 bloquants de kanban-etape-3-agents venaient de là.
**Comment l'appliquer :** pour chaque test de refus, d'erreur ou de régression, le développeur retire ou casse la ligne visée, constate le rouge, restaure, et cite la mutation dans son rapport ; le reviewer en rejoue au moins une.
**Source :** rétrospective kanban-etape-3-agents (05-1, 05-2, 05-3, 07-3, 01-security-1), validée le 2026-11-21.

### F-017 — Français simplifié, à 80 % de l'ASD-STE100   [soft]
**Pourquoi :** une phrase courte, à un seul sens, se lit vite et se comprend d'une seule façon.
**Comment l'appliquer :** rapports, reviews, documents et messages en français, sauf format imposé par le contrat ; une idée par phrase (20 mots au plus pour une instruction, 25 pour une description), voix active, un mot = un sens, condition avant l'action. Les termes techniques restent ; une review garde toutes ses preuves.
**Source :** demande de l'utilisateur, 2026-11-25.

### F-018 — Un test de configuration lit la vraie configuration   [hard]
**Pourquoi :** un test qui écrit lui-même la valeur qu'il vérifie reste vert quand la vraie valeur change ; au ticket 08 de kanban-etape-4-relecteur, donner des outils au juge ou le passer sur Haiku laissait toute la suite verte.
**Comment l'appliquer :** un test qui vérifie un profil, un plafond, une liste d'outils ou un modèle lit la valeur dans le code de production, jamais dans une copie écrite dans le test ; le reviewer rejoue une mutation de cette valeur.
**Source :** rétrospective kanban-etape-4-relecteur (08-1), validée le 2026-11-26.

### F-019 — Chaque protection nommée par le ticket a son test   [hard]
**Pourquoi :** dans comptes, 4 bloquants `missing-mitigation` (C12, C22, C26, C28) et 3 bloquants `[tests]` venaient d'une protection ou d'un élément d'une liste (« chaque méthode ») sans test.
**Comment l'appliquer :** à l'étape tests, le rapport du développeur donne, pour chaque protection `Cnn` du ticket et chaque élément d'une liste d'un critère, le test qui la prouve et la mutation qui le met au rouge ; un élément sans test est un manque, pas un oubli toléré.
**Source :** rétrospective de comptes (kanban-agent), 2026-11-30 (02-security-1, 06-1, 06-security-1, 09-security-1, 10-security-1).
