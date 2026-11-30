# 33: un test faux découvert à l'étape code a un chemin de retour

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
À l'étape `code`, le développeur ne peut toucher aucun test (garde `software_engineer`). S'il découvre qu'un test du commit rouge est faux (mauvaise attente, aide de test qui prend un autre chemin), il n'a aujourd'hui aucune issue : l'orchestrateur a dû faire 3 commits `tests-fix` manuels dans kanban-etape-3-agents (tickets 02, 05, 07), chaque fois avec l'accord de l'utilisateur.

- Le développeur peut terminer son passage par un verdict « test faux » qui nomme le test et la raison, sans changer de code.
- `advance` accepte ce verdict sans compter de tentative et passe le ticket en phase `tests-fix` ; `next` relance le développeur à l'étape tests, limitée aux tests nommés (le garde refuse tout autre test).
- Le commit `tests-fix-N` est fait par `advance`, puis la phase revient à `code`.

## Critères
1. Un verdict « test faux » sur un test nommé mène à `tests-fix`, sans tentative comptée.
2. À `tests-fix`, modifier un test non nommé est refusé.
3. Après le commit `tests-fix-N`, `next` renvoie à `code` avec le commit rouge d'origine.

4. Une review bloquante qui mêle des constats `[tests]` et d'autres catégories mène d'abord à `tests-fix`, puis à `code` ; aucun constat `[tests]` ne part en phase `code`.

Source : rétrospective kanban-etape-3-agents, validée le 2026-11-21. Prioritaire depuis la rétrospective kanban-etape-4-relecteur (2026-11-26) : deux commits `tests-fix` manuels de plus (05 : un ancien test hors liste de l'architecture, devenu faux ; 08 : review mêlant `[tests]` et `[spec]`, envoyée en phase `code`). Retrouvé dans comptes (kanban-agent, 2026-11-30) : trois `tests-fix` manuels de plus (09, 11, 13), dont deux tests faux découverts à l'étape code.
