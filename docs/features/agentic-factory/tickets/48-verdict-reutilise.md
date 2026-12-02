# 48: un seul make check par passage

Status: ready
Blocked by: 47
Security boundary: no

## Ce que livre ce ticket
Chaque passage de `factory-developer` lance deux `make check` complets sur le même état : le hook `Stop` (`factory guard`) puis `factory advance`. Sur `interface` (kanban-agent), c'est 2 à 3 minutes perdues par passage, sur 47 passages du développeur. Demandé par l'utilisateur le 2026-12-02 (« ma software factory est trop over-engineering et les features prennent trop de temps »).

`guards.check` garde le dernier verdict **accepté** par projet, avec l'empreinte de ce qu'il a jugé : agent, fonctionnalité, ticket, HEAD du projet, contenu des fichiers modifiés ou non suivis (hors ignorés), HEAD et fichiers modifiés de l'usine. Un appel avec la même empreinte rend ce verdict sans relancer les contrôles. Un refus n'est jamais réutilisé : il est toujours recalculé.

## Critères
1. Deux appels sur un état inchangé : les contrôles tournent une seule fois.
2. Un fichier modifié entre les deux : les contrôles tournent de nouveau.
3. Un refus n'est pas réutilisé.
4. Un autre agent ou un autre ticket sur le même état : les contrôles tournent de nouveau.

Source : demande de l'utilisateur, 2026-12-02.
