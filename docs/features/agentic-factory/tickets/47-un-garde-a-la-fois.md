# 47: un garde à la fois par projet

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Quand `factory-developer` s'arrête, son hook `Stop` lance `factory guard`, qui exécute `make check` (build Vite compris). Le rapport de l'agent arrive avant la fin de ce garde. Si l'orchestrateur lance `factory advance` à ce moment, deux `make check` tournent en même temps : le second build échoue sur le verrou de Vite (`scanCommandLocks`), et le refus compte comme une tentative. Vu aux tickets 06, 08 et 13 de `interface` (kanban-agent), 2026-12-01 et 2026-12-02.

`guards.check` prend un verrou exclusif par projet (`fcntl.flock` sur un fichier du dossier temporaire, nommé d'après le chemin du projet) : un second appel attend la fin du premier au lieu de lancer ses commandes en parallèle. Le hook, `factory guard` et `factory advance` passent tous par `check`.

## Critères
1. Tant qu'un verrou du projet est tenu, `check` attend ; il s'exécute dès que le verrou est rendu.
2. Deux projets différents ne s'attendent pas.

Source : interface, refus du ticket 13 (2026-12-02).
