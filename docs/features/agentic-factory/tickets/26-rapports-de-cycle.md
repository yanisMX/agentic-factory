# 26: `next` transmet les rapports de tous les cycles de fin

Status: ready
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Écart relevé à la rétrospective du socle de kanban-agent (2026-11-17) : au second cycle des phases de fin, `factory next` a transmis `qa-report.md` (cycle 1) à l'intégrateur, mais pas `qa-report-2.md`, qui portait le verdict à jour. `factory/next_step.py` cherche une liste fixe de noms (`spec.md`, `architecture.md`, `design.md`, `qa-report.md`). Si le cycle 1 avait été `fail` et le cycle 2 `pass`, l'intégrateur aurait lu un verdict périmé. Le brief des phases de fin liste désormais les rapports de tous les cycles, comme il le fait déjà pour `reviews/*.md`.

## Critères d'acceptation
- [ ] Au second cycle, le brief de `factory-integrator` liste `qa-report.md` et `qa-report-2.md`
- [ ] Les rapports d'intégration des cycles précédents (`integration-report.md`, `integration-report-<n>.md`) sont listés dans le brief des phases de fin
- [ ] L'ordre des rapports suit le numéro du cycle : `qa-report.md` avant `qa-report-2.md`, `qa-report-2.md` avant `qa-report-10.md`
- [ ] Au premier cycle, le brief est inchangé
- [ ] Un test de régression reproduit le cas du socle de kanban-agent (règle F-001)

## Notes
- Code concerné : `factory/next_step.py`, `_feature_step` (liste `names`). Les noms des rapports par cycle sont déjà définis dans `factory/reviews.py` : réutiliser cette source plutôt que dupliquer les motifs.
- Le tri alphabétique ne suffit pas (`qa-report-10.md` avant `qa-report-2.md`).
