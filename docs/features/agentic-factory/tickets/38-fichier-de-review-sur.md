# 38: le fichier de review est nommé par l'usine et ses marqueurs sont vérifiés

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
L'orchestrateur recopie à la main le rapport d'un reviewer dans le fichier de review. Deux erreurs de copie dans kanban-etape-4-relecteur ont faussé l'usine :
- dans 08-1, « [blocking] [tests] [tests] » est devenu « [blocking] [tests] » : `advance` n'a pas vu le marqueur `[tests]` et a envoyé le ticket en phase `code` au lieu de `tests-fix` ;
- au cycle 2 de la sécurité finale, `final-security.md` a été écrasé au lieu d'écrire `final-security-2.md` (refusé par le garde « lecture seule », sans dégât).

Ce que livre le ticket :
- `factory next` affiche, pour un agent de review, la ligne `→ Écrire : <chemin du fichier de review attendu>` ;
- `advance` refuse un constat bloquant dont la catégorie est `tests` sans second marqueur `[tests]`, avec un message qui rappelle le format `[blocking] [catégorie] [tests]`.

## Critères
1. Pour `review`, `security-review` et `final-security`, `next` affiche le chemin exact du fichier à écrire, numéro de cycle compris.
2. Un constat `[blocking] [tests]` sans second marqueur est refusé par `advance`, sans tentative comptée.
3. Un constat `[blocking] [tests] [tests]` mène à `tests-fix`, comme aujourd'hui.

Source : rétrospective kanban-etape-4-relecteur (08-1, final-security cycle 2), validée le 2026-11-26.
