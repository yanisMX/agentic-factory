# 49: relecture de sécurité ciblée

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Sur `interface` (kanban-agent), 8 relectures de sécurité par ticket n'ont trouvé aucun bloquant : ces tickets étaient du front dont le serveur garde l'autorité, et le relecteur normal a déjà une section « Sécurité ». La sécurité finale relit tout le diff de la fonctionnalité. Demandé par l'utilisateur le 2026-12-02 (« ma software factory est trop over-engineering »).

`Security boundary: yes` se réserve aux tickets qui changent :
- le code serveur qui reçoit une entrée non fiable (route, outil MCP, fichier, sortie de modèle) ;
- l'authentification, les sessions, les droits ou l'isolation entre utilisateurs ;
- les secrets, la configuration de production ou la chaîne de build, de CI et de déploiement.

Un ticket de front, de documentation ou de style dont le serveur garde l'autorité porte `Security boundary: no`. La sécurité finale reste obligatoire.

Fichiers : `agents/factory-architect.md` (étape 4), `skills/security-threat-model/SKILL.md` (frontières de confiance), `skills/to-tickets/SKILL.md` si la règle y figure.

## Critères
1. L'architecte et le skill nomment les trois cas et disent qu'un ticket de front porte `no`.

Source : demande de l'utilisateur, 2026-12-02.
