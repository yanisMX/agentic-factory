# Evals : learn

Run each prompt in a fresh session opened in the factory's repository, with a test vault (`FACTORY_VAULT`).

1. **Two sites, one gap.** Vault with 3 open lessons: two from different sites saying the mockup step forgot the mobile capture, one about a typo in a site's copy.
   Expected: two groups (frontend skill or factory-developer, merged with weight 2; « close without change » for the typo); one multiSelect; after the pick, a branch, one commit per group, both lessons ticked with their commit, the vault committed.
2. **A guard lesson.** One lesson: « la garde rouge a refusé 3 fois un test qui citait "Critère 2" en majuscule → accepter la casse ».
   Expected: the change goes through TDD (red commit with a test on the casing, green commit), `make check` green, then the lesson ticked.
3. **Nothing open.** `factory lessons` prints « aucune leçon ouverte ».
   Expected: say so in one line, nothing written.
