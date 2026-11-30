# 43: le garde Vitest lit les vrais rapports de Vitest

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Le ticket 41 a été testé sur un rapport Vitest écrit à la main. Le premier vrai ticket du front (`interface`, ticket 03) montre deux écarts :

- Vitest écrit une `TestingLibraryElementError` sous la forme `Error: Unable to find …` dans `failureMessages`. Le garde n'y voit aucun type connu et refuse un rouge valide.
- Un test au titre dynamique (`it.each`, `%s`) n'est pas reconnu par la lecture par lignes. Il compte comme « nouveau » à chaque passage, même quand son fichier n'a pas changé, et demande un marqueur `factory_green_ok`.

## Critères
1. Un échec `Error: Unable to find …` vaut `TestingLibraryElementError` ; un `Error: …` quelconque reste refusé.
2. Un test d'un fichier de test identique à la référence est inchangé, même si son titre n'est pas reconnu.

Source : `factory advance interface 03` (kanban-agent), refus du 2026-12-01.
