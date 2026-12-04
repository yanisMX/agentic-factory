# 08: point de départ « site »

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
`factory init --site <nom>` pose un projet neuf : FastAPI et SQLite pour l'API ; React, Vite, TypeScript, shadcn/ui, Tailwind et Motion pour le front, construit en fichiers statiques servis par FastAPI sur la même origine. Tests pytest et Vitest avec Testing Library. Le projet contient un Dockerfile, une route `/health` testée, un fichier `<site>.caddy`, la CI et un `AGENTS.md` avec les consignes d'orchestration. Les règles du front viennent de la skill `frontend`.

User stories : 2, 32, 33.

## Critères
1. `factory init --site demo` dans un dossier vide pose le projet ; `make check` y passe sans modification, pytest et Vitest compris. (critère 20)
2. Le projet contient Dockerfile, `/health` testée, `<site>.caddy`, CI et `AGENTS.md`. (critère 21)
3. Sur un dossier non vide, la commande refuse sans rien écrire.
