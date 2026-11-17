# 08: `factory advance` : garde-fou du test writer et commit rouge

Status: ready
Blocked by: 05, 06, 07
Spec stories: 26, 27, 28, 33, 37, 62
Security boundary: yes

## What to build
Pour les phases `ready` et `tests-fix`, `advance` exécute le garde-fou du test writer et crée le commit rouge. Le garde-fou combine : lint vert, fichiers modifiés limités aux tests et aux squelettes déclarés, squelettes conformes, tests inchangés verts, tests nouveaux ou modifiés rouges sur `AssertionError` ou `NotImplementedError` uniquement (sauf marqueur justifié).

## Acceptance criteria
- [ ] Passage honnête → commit `factory(NN): red`, `red_commit` enregistré, ticket en phase `code`
- [ ] Un nouveau test vert sans marqueur → refus
- [ ] Un nouveau test en échec sur `ImportError` ou erreur de syntaxe → refus
- [ ] Un ancien test cassé → refus
- [ ] Une implémentation ou un champ de modèle dans un squelette → refus
- [ ] Un fichier modifié hors tests et squelettes déclarés → refus
- [ ] Phase `tests-fix` : même garde-fou, puis retour en phase `code`

## Seams under test
`advance.advance` et la CLI `factory advance`.

## Notes
À partir de ce ticket, le cycle rouge → vert est vérifié mécaniquement : les tickets suivants peuvent l'utiliser à la main.
