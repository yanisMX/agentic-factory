# 17: écriture sûre de la table des rôles

Status: in-progress
Blocked by: 14
Spec stories: 1, 2
Security boundary: yes
Kind: code

## What to build
Finir l'écriture de la table des rôles, d'après les reviews 14-2 et 14-security-1. Chaque refus passe par la CLI, affiche « Refusé : … », renvoie 1 et laisse les fichiers inchangés.

## Acceptance criteria
- [ ] 1. `roles set` et `roles reset --project` refusent d'écrire quand le dossier `<projet>/.factory` est un lien symbolique ; la cible du lien reste inchangée. La règle est notée sous C13 dans `architecture.md`.
- [ ] 2. L'écriture du fichier ne suit pas un lien posé entre le contrôle et l'écriture (ouverture sans suivre les liens, par exemple `O_NOFOLLOW`).
- [ ] 3. Une erreur d'écriture (dossier ou fichier en lecture seule) donne « Refusé : … » avec le nom du fichier, sans traceback.
- [ ] 4. `vault.set_config` refuse U+2028 et U+2029.
- [ ] 5. Un `config.toml` côté projet qui est un dossier est refusé par `set` et `reset`, comme côté usine.

## Seams under test
CLI (`factory.cli.main`) avec un `XDG_CONFIG_HOME` temporaire ; `vault.set_config`.

## Notes
Reviews `reviews/14-2.md` et `reviews/14-security-1.md`.

Reviews 07-3 et 07-security-1, à appliquer ici : réutiliser les aides d'écriture et de lecture sûres créées au ticket 07 pour la table des rôles. Dans l'écriture par `mkstemp`, fermer le descripteur si `os.fdopen` échoue.

Review 07-4, à appliquer ici : ajouter un test de `safe_io.read_text_safe` sur une FIFO qui a un écrivain ouvert, pour prouver le contrôle `S_ISREG` (aujourd'hui aucun test ne le fait échouer). Dans `tests/test_conversations.py`, remonter en tête de fichier les imports placés au milieu (`# noqa: E402`).

Revues 09-2 et 09-security-2, à appliquer ici :
- `roles_store` (`_read`, `fingerprint`) et `gitops.cli_config_fingerprint` lisent par `safe_io.read_text_safe` (borne de 1 Mio, `S_ISREG`, `O_NOFOLLOW | O_NONBLOCK`), avec une empreinte distincte pour un fichier illisible.
- `next` refuse de démarrer un passage quand l'empreinte courante (`roles_config`, `cli_config`, `git_meta`) diffère de la référence gardée par l'instantané du même ticket ; le message demande d'annuler le changement.
- Tests manquants : empreinte « absent » (`-`) contre « non régulier » (`!`) par la CLI ; clé « même fonctionnalité » de `snapshot.take` (autre fonctionnalité, même numéro) ; changement de ticket par un vrai `next` au lieu d'un `snapshot.json` réécrit.

Revues 10-2 et 10-security-1, à appliquer ici :
- Test CLI : `factory.runner.os.open` échoue sur le journal → code 1, aucun rapport, verrou de délégation levé (prouve le `except OSError` de `LocalLauncher.launch`).
- `runner.drain` : mettre `log_path.unlink` dans le même `try` que `os.open`.
- `SocketLauncher._exchange` : échéance totale de l'échange, délai restant réduit avant chaque `recv`.
- `launch.from_env` : `FACTORY_DELEGATE_SOCKET=""` (définie mais vide) refusée avec le code 1, pas de lancement local (C15) ; ajouter le cas au test `from_env`.
- `launch.parse_reply` : attraper `RecursionError` et la rendre en `BrokerError` ; ajouter un JSON très imbriqué à `MALFORMED`.

Revue 11-1 : `gitops.cli_config_fingerprint` lit tout fichier sous `.codex/` et `.agents/` sans plafond de taille totale ni de nombre de fichiers. Fixer un plafond (taille totale, nombre de fichiers) au-delà duquel le passage est refusé avec un message clair.
