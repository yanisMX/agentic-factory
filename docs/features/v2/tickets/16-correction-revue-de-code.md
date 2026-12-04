# 16: correction de la revue de code de la branche

Status: ready
Blocked by: 15
Security boundary: yes

## Ce que livre ce ticket
Corrige les défauts trouvés par `/code-review` sur `feature/v2`, avant de toucher au vrai serveur (ticket 12). Le constat sur `httpx2` est écarté : c'est le paquet de pydantic que Starlette utilise.

## Critères
1. `socle-apply` valide le Caddyfile du commit, avec les fichiers des sites, avant de toucher au `.env`, aux conteneurs et au Caddyfile en place. Invalide : rien ne change sur le serveur.
2. Le verrou : `claim` exige un outil et un modèle. Tant que le verrou est actif, une commande d'un autre orchestrateur identifié est refusée et ne renouvelle pas le verrou.
3. Journal : un champ avec un retour à la ligne ou un `|` ne crée jamais de ligne ni de champ. Une ligne illisible ne fait pas planter la synthèse.
4. Garde rouge en tests-fix : un ancien test au corps inchangé qui casse pour une autre raison qu'une assertion reste « test existant cassé ».
5. `make check` d'un site reste vert avec un vrai `.env`, une base `*.db` ou des captures `shots/` en local.
6. Défauts mineurs : `--keep-key` crée la clé en 0600 dès sa création ; `factory deployed` lit la seule sortie standard de `gh` et refuse proprement un `headSha` vide ; `factory shots` retire les anciennes captures ; `init --socle` écrit en UTF-8.
