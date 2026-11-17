# 01: Socle de l'usine : paquet, contrôles et CI

Status: ready
Blocked by: None
Spec stories: 7, 8, 18, 19, 20
Security boundary: no

## What to build
Le dépôt de l'usine a son propre outillage, avant toute logique : un paquet Python vide mais exécutable (`python3 -m factory --version`), les outils de développement déclarés à part (ruff, mypy, pytest, import-linter, gitleaks), `make lint`, `make test`, `make check`, une CI qui rejoue `make check`, le `.gitignore` qui exclut transcriptions, mémoire personnelle et secrets, et les licences des skills réutilisés.

## Acceptance criteria
- [ ] `python3 -m factory --version` fonctionne sans aucune dépendance installée
- [ ] `make check` enchaîne lint, types, invariants d'imports, tests, secrets, et échoue à la première porte rouge
- [ ] `make lint` et `make test` sont lançables seuls
- [ ] Un contrat d'imports interdit à `machine.py` d'importer des modules d'E/S, et à tout autre module que `gitops.py` de lancer `git`
- [ ] Un secret factice ajouté au dépôt fait échouer `make check`
- [ ] La CI exécute `make check` à chaque push
- [ ] Le dossier des licences contient la licence MIT de mattpocock/skills

## Seams under test
`make check` et `python3 -m factory`.

## Notes
Le paquet n'a aucune dépendance d'exécution ; seuls les outils de développement sont déclarés.
