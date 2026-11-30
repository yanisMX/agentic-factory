# 36: `next` annonce le commit rouge d'origine, pas le dernier tests-fix

Status: backlog
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Après un commit `tests-fix-N`, `factory next` affiche ce commit sous « Commit rouge ». Le développeur et le reviewer partent alors d'un mauvais point de départ pour lire les tests du ticket (constaté dans kanban-etape-3-agents, tickets 05 et 09).

- `next` affiche le commit `red` du ticket sous « Commit rouge » et, s'il y en a, les commits `tests-fix-N` sur une ligne à part.
- Le garde `software_engineer` continue de comparer avec le dernier commit rouge ou tests-fix (comportement inchangé).

## Critères
1. Après un `tests-fix-1`, `next` affiche le commit `red` d'origine et le `tests-fix-1` à part.
2. Le garde de l'étape code refuse toujours une modification de test postérieure au dernier tests-fix.

Source : rétrospective kanban-etape-3-agents, validée le 2026-11-21. Retrouvé dans comptes (kanban-agent, 2026-11-30) : après les `tests-fix` manuels des tickets 09, 11 et 13, l'orchestrateur a dû donner la bonne plage de diff aux relecteurs à la main.
