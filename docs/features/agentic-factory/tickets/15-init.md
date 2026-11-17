# 15: `factory init` et gabarits de projet

Status: ready
Blocked by: 01, 12
Spec stories: 9, 10, 11, 12, 13, 18, 25
Security boundary: no

## What to build
`factory init` prépare un projet : `docs/architecture.md` (10 sections), `docs/standards.md`, la fonctionnalité `socle` avec le ticket 00 (outillage Python : `make lint`, `make test`, `make check`, contrats d'imports, gitleaks, CI) et, pour un projet existant, le ticket 01 « documenter l'existant ». Les gabarits d'architecture de fonctionnalité (6 sections, avec le bloc `factory-skeleton`) sont fournis.

## Acceptance criteria
- [ ] Dans un dossier vide, `init` crée les fichiers attendus et le ticket 00
- [ ] Dans un projet existant, il crée aussi le ticket 01
- [ ] Un fichier existant n'est jamais écrasé : il est signalé
- [ ] Aucun `CLAUDE.md` n'est créé
- [ ] Les gabarits contiennent exactement les sections convenues
- [ ] Le ticket 00 généré décrit les 5 portes, sans seuil de couverture

## Seams under test
`init` et la CLI `factory init`, sur des dossiers temporaires.

## Notes

