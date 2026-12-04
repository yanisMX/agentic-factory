# 32: kit de déploiement, la prod ne se modifie que par le pipeline

Status: draft
Blocked by: None
Security boundary: yes

> **Remplacé le 2026-12-04** par les tickets 10 (dépôt socle), 11 (déploiement du site) et 12 (migration de kanban-agent) de la fonctionnalité `v2`. Ne pas lancer ce ticket.

> **À ne pas lancer avant le 2ᵉ projet qui se déploie.** Décision prise avec l'élève le 2026-11-19 : on généralise avec deux exemples réels, pas un seul (démarche lean, « règle de trois »). Ce ticket conserve le savoir-faire et les leçons de kanban-agent jusque-là. Au démarrage, le confronter au 2ᵉ projet et corriger le tableau « générique / propre au projet » avant d'écrire du code.
>
> **Mise à jour du 2026-12-04 :** l'utilisateur veut héberger plusieurs sites sur le même serveur. Le kit se coupe en deux niveaux : un **socle serveur**, posé une fois par machine, et un **kit projet**, posé une fois par site (section « Plusieurs sites sur un serveur »).

## Ce que livre ce ticket
Une commande de l'usine (par exemple `factory init --deploy`, à trancher) qui pose dans un projet le système de déploiement construit à la main pour kanban-agent (PR n°1 à 4, 2026-11-19), paramétré par quelques valeurs. Le projet obtient alors, sans le reconstruire :

- **Une seule voie vers la prod** : après une CI verte sur un push de `main`, `.github/workflows/deploy.yml` (déclenché par `workflow_run`, `contents: read`, aucune action tierce) déploie ce commit précis. Aucun déploiement depuis un poste.
- **Une clé SSH bridée** : commande forcée `restrict,command="/home/deploy/bin/<projet>-deploy"`. Le point d'entrée n'accepte que `backup`, `logs` ou un SHA complet d'un commit de `origin/main`.
- **Aucune clé GitHub sur le serveur** : le serveur lit le dépôt avec le jeton éphémère du job (stdin, puis `GIT_CONFIG_*`, jamais sur disque).
- **Le `.env` fabriqué par le workflow** depuis les secrets et variables GitHub ; le serveur n'accepte que les noms déclarés dans `.env.example`.
- **Un serveur remplaçable** : le socle serveur (`cloud-init.yml` : utilisateur `deploy`, Docker officiel, root et mots de passe interdits, Caddy partagé). Changer de serveur = cloud-init, puis redéployer chaque site et mettre à jour ses `DEPLOY_HOST`, `DEPLOY_KNOWN_HOSTS` et `DOMAIN`.
- **L'exploitation par workflows** : sauvegarde chiffrée par `age` en artefact (clé privée sur le poste de l'élève seulement), logs à la demande.
- **Les tests des invariants**, posés avec le kit (voir `tests/test_deploy.py` de kanban-agent).

## Générique ou propre au projet (à revoir au 2ᵉ projet)

| Élément | Paramètre attendu |
|---|---|
| `deploy.yml`, `logs.yml` | aucun |
| Point d'entrée (`deploy-hook.sh`) | URL du dépôt, dossier sur le serveur, nom du point d'entrée |
| `server-deploy.sh` | chemin du health check |
| Liste des variables du `.env` | aucun : elle vient de `.env.example` (le workflow doit la lire ou la générer, au lieu d'une liste en dur vérifiée par un test) |
| `cloud-init.yml` | **socle serveur**, pas projet : une fois par machine ; les clés bridées des sites s'y ajoutent une par une |
| Caddy | **socle serveur** : un seul Caddy partagé ; le projet ne fournit que son fichier `<site>.caddy` (domaine, port, délais) |
| `name:` du projet Compose | nom du projet (les volumes en dépendent) |
| Sauvegarde | **ce qu'il faut sauvegarder** (SQLite, Postgres, fichiers, rien) : le point le plus incertain |

## Plusieurs sites sur un serveur (2026-12-04)
Aujourd'hui, le Compose de kanban-agent contient son propre Caddy, qui prend les ports 80 et 443. Un seul conteneur peut tenir ces ports : un 2ᵉ site avec son Caddy ne démarre pas.

**Socle serveur** (une fois par machine) :
- `cloud-init.yml` : utilisateur `deploy`, Docker, pare-feu (22, 80, 443), root et mots de passe interdits.
- Un Caddy partagé, seul détenteur des ports 80 et 443, sur un réseau Docker externe commun (par exemple `web`). Il charge un fichier par site : `import /etc/caddy/sites/*.caddy`.
- Les certificats HTTPS restent dans le volume du Caddy partagé.

**Kit projet** (une fois par site) :
- Un projet Compose au nom fixe, sans service Caddy ni `ports:`, branché sur le réseau `web`. Seul le service exposé rejoint `web` ; les autres restent sur le réseau interne du projet.
- Un fichier `<site>.caddy` versionné dans le projet. Le déploiement le copie dans `/etc/caddy/sites/`, valide la configuration (`caddy validate`), puis recharge Caddy (`caddy reload`). Une configuration invalide arrête le déploiement sans toucher au Caddy en marche.
- Sa clé bridée et son point d'entrée `<projet>-deploy` : un site ne peut pas déployer un autre site.
- Ses secrets, son `.env` et sa sauvegarde, séparés des autres sites.

**Migration de kanban-agent** : retirer `caddy` de son Compose, brancher `agent` sur `web`, déplacer son Caddyfile vers `kanban.caddy`. Le certificat est redemandé par le Caddy partagé ; prévoir une courte coupure.

**Agents de code et prod** : herdr ou d'autres agents de code ne tournent pas sous l'utilisateur `deploy` et n'ont pas accès aux clés de déploiement. Sinon, un agent modifierait la prod hors du pipeline. Préférer une machine de dev séparée.

Questions ouvertes :
- Qui pose et met à jour le Caddy partagé : `cloud-init.yml` seul, ou un petit dépôt « socle » avec son propre pipeline ? Recommandation : un dépôt socle, pour que le Caddy partagé suive aussi la règle « la prod ne se modifie que par le pipeline ».
- Le point d'entrée d'un site écrit dans `/etc/caddy/sites/` : limiter ce droit à son seul fichier `<site>.caddy`.

## Leçons de kanban-agent à garder (2026-11-19)
1. **Ne pas présumer du format d'un jeton tiers.** Le premier déploiement a refusé le jeton éphémère de GitHub (`^[A-Za-z0-9_.-]{20,255}$` trop strict). Exiger seulement des caractères visibles.
2. **Un composant hors du clone doit se mettre à jour par le déploiement.** Le point d'entrée vivait dans `~/bin/` : sa correction a demandé une intervention manuelle. `server-deploy.sh` l'installe maintenant depuis le commit déployé, par renommage atomique, après `/health`.
3. **Deux CI peuvent finir dans le désordre.** Le serveur retient le dernier commit déployé et ignore tout commit plus ancien ; le même commit reste accepté (changement de secret).
4. **Exécuter le script de déploiement depuis Git, par stdin** (`git show <sha>:scripts/server-deploy.sh | bash -s`), pour qu'un `checkout` ne le réécrive pas pendant qu'il tourne.
5. **Le nom du projet Compose ne doit pas dépendre du dossier**, sinon un clone ailleurs repart de volumes vides.
6. **Vérifier une copie avant de la chiffrer** (en-tête SQLite), pour ne jamais ranger une erreur en guise de sauvegarde.
7. **L'amorçage d'un serveur existant** (installation manuelle unique, test des refus de la clé bridée) se documente comme procédure, avec la liste des tentatives d'abus à rejouer.

## Critères d'acceptation (provisoires)
- [ ] Le kit se pose dans un projet vierge de l'usine et dans le 2ᵉ projet réel ; `make check` reste vert
- [ ] Les paramètres sont demandés ou lus une seule fois ; aucun nom de projet, dépôt ou chemin du Kanban ne reste en dur
- [ ] Les tests des invariants du kit sont posés avec lui et passent
- [ ] La procédure de mise en production (secrets, cloud-init, premier déploiement, changement de serveur, restauration) est dans le README généré
- [ ] Les 6 tentatives d'abus de la clé bridée (shell, commande piégée, PTY, jeton absent, jeton piégé, tunnel) sont rejouables par un script de vérification
- [ ] kanban-agent peut adopter le kit sans changement de comportement (non-régression)
- [ ] Deux sites tournent sur le même serveur, chacun avec son domaine HTTPS, derrière le Caddy partagé
- [ ] La clé bridée d'un site refuse de déployer un autre site, et son point d'entrée ne peut écrire que son propre `<site>.caddy`
- [ ] Un `<site>.caddy` invalide fait échouer le déploiement sans couper les autres sites

## Notes
- Lien avec l'autonomie visée par l'élève : avec ce kit, **fusionner dans `main`, c'est déployer**. La fusion automatique ne devient acceptable que parce que la protection de la prod est mécanique (CI, clé bridée, prod qui ne recule pas, `/health`, `git revert`).
- Pistes non retenues pour l'instant : déclenchement manuel (`workflow_dispatch`) du déploiement (limite de 30 jours de `gh run rerun` documentée à la place) ; ignorer les fusions qui ne touchent que la doc ; environnement GitHub avec approbation (payant sur dépôt privé).
- Référence : kanban-agent, `README.md` (« Mise en production »), `scripts/deploy-hook.sh`, `scripts/server-deploy.sh`, `.github/workflows/{deploy,backup,logs}.yml`, `deploy/cloud-init.yml`, `tests/test_deploy.py`.
