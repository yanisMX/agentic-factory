# 20: Garde-fou « configuration des outils inchangée »

Status: ready
Blocked by: None
Spec stories: 36, 40
Security boundary: yes

## What to build
Le software engineer ne peut plus affaiblir une porte par la configuration : les fichiers de configuration des contrôles (`pyproject.toml` pour ses sections d'outils, `Makefile`, `.gitleaks.toml`, contrats d'imports, CI) doivent être identiques à ceux du commit rouge, sauf sur le ticket qui pose l'outillage (`Kind: tooling`).

## Acceptance criteria
- [ ] Une section `[tool.*]` de `pyproject.toml`, le `Makefile`, `.gitleaks.toml` ou la CI modifiés depuis le rouge → refus
- [ ] L'ajout d'une dépendance d'exécution (`[project]`) reste permis
- [ ] Un ticket `Kind: tooling` (le ticket 00 généré par `init`) en est exempté

## Seams under test
`advance.advance` et `factory guard`.

## Notes
Écarts 3 et 5 du projet d'essai (ticket 16).
