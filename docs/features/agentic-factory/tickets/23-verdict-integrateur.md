# 23: Verdict de l'intégrateur lu par advance

Status: ready
Blocked by: 19
Security boundary: no
Kind: feature

## Ce que livre ce ticket
Écart 8 du projet d'essai : l'intégrateur a conclu `blocked` et `advance` a quand même terminé la fonctionnalité. L'orchestrateur écrit le verdict de l'intégrateur dans `integration-report.md` (`Status: ready | blocked`) ; `advance` l'exige et le lit.

## Critères d'acceptation
- [ ] Sans `integration-report.md`, `advance <feature> final` refuse en phase d'intégration
- [ ] `Status: ready` → fonctionnalité `done`
- [ ] `Status: blocked` → `needs-ticket` : `next` demande un nouveau ticket, puis la sécurité finale reprend après lui
- [ ] Une ligne `Status:` absente ou autre est refusée
- [ ] Un deuxième rapport s'appelle `integration-report-2.md`
- [ ] L'agent, le skill et le contrat décrivent ce rapport ; une CI illisible faute de remote est une note, pas un `blocked`
