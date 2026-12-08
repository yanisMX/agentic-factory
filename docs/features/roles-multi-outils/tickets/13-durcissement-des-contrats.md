# 13: durcissement des contrats d'imports et du gabarit full

Status: in-progress
Blocked by: 01
Spec stories: 8, 15
Security boundary: yes
Kind: tooling

## What to build
Les contrats d'imports posés au ticket 01 ne bloquent que les imports directs de leur liste. Des modules standard ouvrent pourtant le réseau ou le disque sans passer par eux. Ce ticket étend les listes, et ajoute `.env` au `.gitignore` posé par le profil full. Il vient des recommandations des reviews 01-2 et 01-security-1.

## Acceptance criteria
- [ ] 1. `make check` refuse un import de `shutil`, `http`, `urllib`, `ssl`, `asyncio`, `socketserver` ou `multiprocessing` dans `factory.roles`, `factory.prompt` ou le paquet `factory.tools`.
- [ ] 2. `make check` refuse un import de `http`, `urllib`, `ssl` ou `socketserver` dans tout module de `factory` sauf `factory.launch`, avec les exceptions déjà documentées dans « Changements d'architecture ».
- [ ] 3. Un import indirect d'entrée-sortie (par exemple `factory.roles` qui importe `factory.vault`) est refusé, et un test le garde.
- [ ] 4. Le `.gitignore` posé par `factory init` (profil full) liste `.env` en plus de `.factory/`.
- [ ] 5. `make check` reste vert sur le dépôt actuel.

## Seams under test
Contrats import-linter (par `make check` ou `lint-imports` sur un module fautif temporaire) ; `factory init` dans un dépôt temporaire.

## Notes
Reviews `reviews/01-2.md` et `reviews/01-security-1.md`. Un module existant qui importe déjà l'un de ces modules (comme `shots` pour `socket`) reçoit une exception écrite dans « Changements d'architecture ».
