# 32: kit de déploiement, la prod ne se modifie que par le pipeline

Status: backlog
Blocked by: None
Security boundary: yes

> **À ne pas lancer avant le 2ᵉ projet qui se déploie.** Décision prise avec l'élève le 2026-11-19 : on généralise avec deux exemples réels, pas un seul (démarche lean, « règle de trois »). Ce ticket conserve le savoir-faire et les leçons de kanban-agent jusque-là. Au démarrage, le confronter au 2ᵉ projet et corriger le tableau « générique / propre au projet » avant d'écrire du code.

## Ce que livre ce ticket
Une commande de l'usine (par exemple `factory init --deploy`, à trancher) qui pose dans un projet le système de déploiement construit à la main pour kanban-agent (PR n°1 à 4, 2026-11-19), paramétré par quelques valeurs. Le projet obtient alors, sans le reconstruire :

- **Une seule voie vers la prod** : après une CI verte sur un push de `main`, `.github/workflows/deploy.yml` (déclenché par `workflow_run`, `contents: read`, aucune action tierce) déploie ce commit précis. Aucun déploiement depuis un poste.
- **Une clé SSH bridée** : commande forcée `restrict,command="/home/deploy/bin/<projet>-deploy"`. Le point d'entrée n'accepte que `backup`, `logs` ou un SHA complet d'un commit de `origin/main`.
- **Aucune clé GitHub sur le serveur** : le serveur lit le dépôt avec le jeton éphémère du job (stdin, puis `GIT_CONFIG_*`, jamais sur disque).
- **Le `.env` fabriqué par le workflow** depuis les secrets et variables GitHub ; le serveur n'accepte que les noms déclarés dans `.env.example`.
- **Un serveur remplaçable** : `deploy/cloud-init.yml` (utilisateur `deploy`, Docker officiel, root et mots de passe interdits, seule la clé bridée). Changer de serveur = cloud-init, puis mettre à jour `DEPLOY_HOST`, `DEPLOY_KNOWN_HOSTS` et la variable `DOMAIN`.
- **L'exploitation par workflows** : sauvegarde chiffrée par `age` en artefact (clé privée sur le poste de l'élève seulement), logs à la demande.
- **Les tests des invariants**, posés avec le kit (voir `tests/test_deploy.py` de kanban-agent).

## Générique ou propre au projet (à revoir au 2ᵉ projet)

| Élément | Paramètre attendu |
|---|---|
| `deploy.yml`, `logs.yml` | aucun |
| Point d'entrée (`deploy-hook.sh`) | URL du dépôt, dossier sur le serveur, nom du point d'entrée |
| `server-deploy.sh` | chemin du health check |
| Liste des variables du `.env` | aucun : elle vient de `.env.example` (le workflow doit la lire ou la générer, au lieu d'une liste en dur vérifiée par un test) |
| `cloud-init.yml` | clé publique de GitHub Actions |
| `name:` du projet Compose | nom du projet (les volumes en dépendent) |
| Sauvegarde | **ce qu'il faut sauvegarder** (SQLite, Postgres, fichiers, rien) : le point le plus incertain |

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

## Notes
- Lien avec l'autonomie visée par l'élève : avec ce kit, **fusionner dans `main`, c'est déployer**. La fusion automatique ne devient acceptable que parce que la protection de la prod est mécanique (CI, clé bridée, prod qui ne recule pas, `/health`, `git revert`).
- Pistes non retenues pour l'instant : déclenchement manuel (`workflow_dispatch`) du déploiement (limite de 30 jours de `gh run rerun` documentée à la place) ; ignorer les fusions qui ne touchent que la doc ; environnement GitHub avec approbation (payant sur dépôt privé).
- Référence : kanban-agent, `README.md` (« Mise en production »), `scripts/deploy-hook.sh`, `scripts/server-deploy.sh`, `.github/workflows/{deploy,backup,logs}.yml`, `deploy/cloud-init.yml`, `tests/test_deploy.py`.
