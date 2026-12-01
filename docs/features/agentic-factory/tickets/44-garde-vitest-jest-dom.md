# 44: le garde Vitest reconnaît les assertions de jest-dom

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Un échec d'un matcher de jest-dom (`toHaveAttribute`, `toBeInTheDocument`…) arrive dans le rapport JSON de Vitest sous la forme `Error: expect(element).toHaveAttribute(…)`, avec des codes de couleur ANSI. Le garde n'y voit aucun type connu et refuse un rouge valide (`interface`, ticket 07, tests-fix).

## Critères
1. Un échec `Error: expect(…)…`, avec ou sans codes ANSI, vaut `AssertionError`.
2. Un `Error: …` quelconque reste refusé.

Source : `factory advance interface 07` (kanban-agent), refus du 2026-12-01.
