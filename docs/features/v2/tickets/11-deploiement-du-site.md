# 11: déploiement du site et passage en public

Status: ready
Blocked by: 08, 10
Security boundary: yes

## Ce que livre ce ticket
Reprend le ticket 32 de la v1, niveau projet. Le projet posé par `init --site` reçoit un dépôt GitHub privé créé avec `gh`, ses secrets, et le workflow de déploiement : après une CI verte sur un push de `main` du dépôt lui-même, il déploie ce commit par la clé bridée. Jamais pour une PR venue d'un fork. La ligne `sites.yml` du site est préparée pour le dépôt socle. La spec du site déclare `Visibility: public` ou `private`. Un dépôt `public` passe en public seulement après un scan de secrets (gitleaks) vert sur tout l'historique, journal compris.

User stories : 9, 34, 40, 41, 42.

## Critères
1. Le workflow de déploiement ne se déclenche que sur un push de `main` du dépôt. (critère 22)
2. Une CI lancée par une PR venue d'un fork ne déclenche aucun déploiement. (critère 22)
3. `Visibility: public` et scan vert : le dépôt passe en public après le déploiement. (critère 23)
4. Un secret trouvé : le dépôt reste privé, le déploiement a lieu, le refus est au journal. (critère 23)
