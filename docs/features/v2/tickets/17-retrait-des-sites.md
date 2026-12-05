# 17: retrait d'un site par le socle

Status: ready
Blocked by: 12
Security boundary: yes

## Ce que livre ce ticket
Un site retiré de `sites.yml` disparaît du serveur au prochain Apply, sans shell : sa clé est révoquée (déjà le cas), sa route Caddy retirée, ses conteneurs arrêtés et son dossier archivé. Ses volumes restent, par prudence.

## Critères
1. À l'Apply, le `<site>.caddy` d'un site absent de `sites.yml` est retiré avant le rechargement de Caddy. La validation ne voit plus ce fichier.
2. Ses conteneurs s'arrêtent par `docker compose -p <site> down`, sans `-v` : ses volumes restent.
3. Son dossier `apps/<site>` est archivé sous `apps/.retired/`, et son commit en production est oublié : un retour du site repart d'un clone neuf.
4. Un site encore listé garde sa route, ses conteneurs et son dossier.
