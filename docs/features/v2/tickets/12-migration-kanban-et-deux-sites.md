# 12: migration de kanban-agent et deux sites en ligne

Status: ready
Blocked by: 10, 11
Security boundary: yes

## Ce que livre ce ticket
Sur le serveur : poser le socle, retirer Caddy du Compose de kanban-agent, le brancher sur le réseau partagé, déplacer son Caddyfile vers `kanban.caddy`. Coupure courte acceptée. Puis déployer un 2ᵉ site posé par `init --site`. Ce ticket se vérifie sur le serveur, par une procédure écrite et rejouable.

User stories : 43.

## Critères
1. kanban-agent tourne derrière le Caddy partagé, sans Caddy dans son Compose. (critère 27)
2. Deux sites répondent en HTTPS sur leurs sous-domaines. (critère 26)
3. La procédure de migration est écrite et rejouable.
