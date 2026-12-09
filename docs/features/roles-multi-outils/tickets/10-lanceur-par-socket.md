# 10: lanceur par socket pour le courtier de Studio

Status: in-progress
Blocked by: 06
Spec stories: 5
Security boundary: yes

## What to build
Quand `FACTORY_DELEGATE_SOCKET` est posé, `factory delegate` ne lance pas la CLI : il envoie au courtier (Studio) une demande qui ne nomme que le projet, la fonctionnalité, le ticket, l'outil, le modèle et l'empreinte du passage. Le courtier recalcule le passage, le lance sous l'utilisateur de l'outil et renvoie l'issue. Ce ticket construit le client seul, pas le courtier.

## Acceptance criteria
- [ ] 1. La demande est une ligne JSON `{"v":1, project, feature, ticket, tool, model, spec_sha256}` : ni argv, ni prompt, ni sandbox. (menace C14)
- [ ] 2. Une réponse valide passe par le même `finish` que le lancement local : rapport, journal, passage en attente, codes 0, 75 ou 1.
- [ ] 3. Une réponse mal formée (JSON illisible, rapport de plus de 1 Mo, entier négatif, heure non ISO) donne le code 1 sans rapport.
- [ ] 4. Socket posé mais absent ou fermé : code 1, jamais de lancement local de repli. (menace C15)

## Seams under test
Faux courtier : serveur de socket Unix dans le test, qui enregistre la demande et rend une réponse choisie.

## Notes
Architecture : « Courtier de délégation ». Contrat partagé avec Studio (`~/dev/studio`, spec section « Courtier de délégation »).

Revue 06-security-1 : prouver par la CLI que `FACTORY_DELEGATE_SOCKET` n'atteint pas l'environnement de la CLI déléguée. Ce test n'était pas possible au ticket 06 : `from_env` choisit `SocketLauncher` dès que la variable existe.

Review 06-2, à appliquer ici :
- Refaire le contrôle des liens au début de `delegate.finish`, sur `.factory`, `.factory/delegate` et `tmp/`, ou vérifier que `report_path.parent.resolve()` reste sous `project/.factory`.
- Tester `run_bounded` contre un lien posé à la place de `log_path` : la cible reste intacte, et le journal est un vrai fichier (`unlink` + `O_NOFOLLOW`).
- Le test du lien sur `.factory/delegate` vérifie le message « lien symbolique », pour ne pas passer grâce à `git check-ignore`.

Revue 06-security-2, à appliquer ici : dans `run_bounded.drain`, si `os.open` échoue (lien reposé entre `unlink` et `open`), attraper l'erreur, tuer le groupe et rendre une erreur explicite, au lieu d'arrêter le fil de lecture sans message.

Review 08-1, à appliquer ici :
- Dans `advance`, appeler `pending.take` après les refus précoces sans tentative (ticket inconnu, `Status` incohérent, phase non gérée). Sinon un passage `timeout` ou `error` est perdu, et un second `advance` accepte le travail interrompu. Test : « Status incohérent puis advance : le passage interrompu reste refusé ».
- Refuser ou ignorer un `.factory/delegate/pending` qui est un lien, dans `finish` et dans `take`.

Review 08-4, à appliquer ici : `pending.take` rend `None` quand `(snap.feature, snap.ticket)` diffère des arguments d'`advance`, pour un message juste (pas de faille : `guards/common.py` refuse déjà un instantané d'un autre ticket).
