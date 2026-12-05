# 12: migration de kanban-agent et deux sites en ligne

Status: done
Blocked by: 10, 11
Security boundary: yes

## Ce que livre ce ticket
Sur le serveur : poser le socle, retirer Caddy du Compose de kanban-agent, le brancher sur le réseau partagé, déplacer son Caddyfile vers `kanban.caddy`. Coupure courte acceptée. Puis déployer un 2ᵉ site posé par `init --site`. Ce ticket se vérifie sur le serveur, par une procédure écrite et rejouable.

User stories : 43.

## Critères
1. kanban-agent tourne derrière le Caddy partagé, sans Caddy dans son Compose. (critère 27)
2. Deux sites répondent en HTTPS sur leurs sous-domaines. (critère 26)
3. La procédure de migration est écrite et rejouable.

## Résultat (2026-12-05)
- Décision de l'utilisateur : kanban-agent est un projet de test. L'ancien serveur est supprimé sans migration, et le critère 1 est abandonné. Le travail côté kanban reste sur sa branche locale `feature/socle`, ni poussée ni fusionnée.
- Critère 2 : `pilote` et `pilote2`, posés par `init --site`, répondent en HTTPS (certificats Let's Encrypt) sur `pilote.62-238-36-109.sslip.io` et `pilote2.62-238-36-109.sslip.io`. Chemin suivi : `site setup`, bloc dans `sites.yml`, Apply, `verify-site-key.sh` (contrôle positif compris, toutes les tentatives refusées), push, CI, Deploy.
- Critère 3 : procédure « Nouveau serveur et migration » dans le README du socle. Rejouée pour le socle et les sites, sans shell sur le serveur.
