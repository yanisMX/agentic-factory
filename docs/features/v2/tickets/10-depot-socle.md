# 10: dépôt socle du serveur

Status: ready
Blocked by: None
Security boundary: yes

## Ce que livre ce ticket
Reprend et remplace le ticket 32 de la v1, niveau serveur. Une commande de l'usine pose un dépôt socle privé : `cloud-init` (utilisateur `deploy`, Docker, pare-feu 22, 80 et 443, root et mots de passe interdits), un Caddy partagé seul détenteur des ports 80 et 443 sur un réseau Docker externe commun, et `sites.yml` (nom, sous-domaine, clé publique de déploiement). Son pipeline installe, pour chaque site, une clé bridée qui ne déploie que ce site, et un point d'entrée qui n'écrit que son `<site>.caddy`. Le point d'entrée valide la configuration Caddy avant de la recharger. Les leçons de kanban-agent du ticket 32 s'appliquent.

User stories : 35, 36, 37, 38, 39.

## Critères
1. Une ligne de `sites.yml` produit une clé bridée qui refuse de déployer un autre site. (critère 24)
2. Le point d'entrée d'un site ne peut écrire que son `<site>.caddy`. (critère 24)
3. Un `<site>.caddy` invalide fait échouer le déploiement ; le Caddy en marche garde sa configuration. (critère 25)
4. Les tentatives d'abus de la clé bridée (shell, commande piégée, PTY, tunnel) sont rejouables par un script de vérification.
