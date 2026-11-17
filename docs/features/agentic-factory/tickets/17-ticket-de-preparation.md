# 17: Ticket de préparation des types d'interface

Status: ready
Blocked by: None
Spec stories: 27, 37
Security boundary: no

## What to build
L'architecte peut déclarer, pour un ticket, les types de données dont les tests auront besoin (classes de données, énumérations, alias). Un ticket de préparation les crée avant le commit rouge, et la règle 4 des squelettes reste intacte pour le test writer.

## Acceptance criteria
- [ ] Le gabarit d'architecture de fonctionnalité prévoit la déclaration des types d'interface
- [ ] Un ticket de préparation (`Kind: prep`) est mené par l'architecte ; son garde-fou n'accepte que les types déclarés, sans logique, et `make check` vert
- [ ] `next` place un ticket de préparation avant les tickets qu'il débloque
- [ ] Le test writer d'un ticket suivant importe ces types sans écrire de champ ni d'énumération

## Seams under test
`advance.advance`, `next_step.next_step` et le gabarit d'architecture.

## Notes
Décision de l'élève du 2026-11-17 (question ouverte du ticket 07, option a).
