# 20: rapport Codex lu dans le flux, sans fichier `-o`

Status: in-progress
Blocked by: 19
Spec stories: 4, 6
Security boundary: yes
Kind: code

## What to build
Corriger le défaut bloquant de la revue de sécurité finale (`reviews/final-security.md`). Le rapport d'un passage Codex ne passe plus par le fichier `-o` de `.factory/delegate/tmp/`. Un agent Codex en `workspace-write` peut écrire ce fichier. Le rapport vient du flux JSON, par le dernier événement `agent_message`. Ce ticket corrige aussi trois points mineurs de durcissement de la même revue.

## Acceptance criteria
- [ ] 1. L'argv de Codex ne contient plus `-o`, en premier passage comme en reprise. (revue finale, bloquant)
- [ ] 2. Le rapport d'un passage Codex est le texte du dernier `item.completed` de type `agent_message` du flux. Sans un tel événement, le rapport est vide et le passage suit la règle actuelle d'un rapport absent.
- [ ] 3. Un faux `codex` plante un lien symbolique vers un fichier « secret » à l'ancien chemin du dernier message. Le rapport ne contient pas le texte du secret, et le secret reste identique octet pour octet. (revue finale, test demandé)
- [ ] 4. `LocalLauncher` ne lit aucun fichier de `.factory/delegate/tmp/` hors de `safe_io`.
- [ ] 5. `factory delegate` écrit le rapport par `safe_io.write_text_atomic`, et non plus par `unlink()` suivi de `write_text()`. Un lien planté au chemin du rapport n'est pas suivi. (revue finale, mineur `delegate.py:285`)
- [ ] 6. Une valeur `reset_at` de la sonde `agy usage --json` qui n'est pas une date ISO, ou qui contient un caractère de contrôle, n'entre pas dans le message de `factory delegate`. La même règle s'applique que dans `parse_reply`. (revue finale, mineur `agy.py:97-99`)
- [ ] 7. Un lien planté à la place du dossier `<stem>-scratch` n'est pas suivi par `mkdir`. Le passage est refusé avec un message nommé. (revue finale, mineur `launch.py:66`)

## Seams under test
- `CodexAdapter.argv` et `CodexAdapter.events`/`outcome`.
- `LocalLauncher` avec un faux `codex` (script du scratchpad de test).
- CLI `factory delegate` avec un faux outil.

## Notes
- La recommandation de la revue est de supprimer `-o` : l'événement `agent_message` est déjà lu par `events` (`factory/tools/codex.py`). La suppression enlève à la fois la lecture par l'usine et l'écriture par Codex à travers le lien. Elle ne demande aucune hypothèse sur le comportement de Codex.
- Si `PassSpec.last_message_path` ne sert plus à aucun outil, retire-le. Vérifie d'abord agy et Claude Code.
- Mets à jour `architecture.md` (point d'entrée 4, menaces C5 et C7) et `tests/fixtures/tools/README.md` si un enregistrement cite `-o`.
- Ne lance aucun vrai `codex`, `agy` ou `claude -p`.
- Ne copie jamais le dépôt avec son dossier `.git/`.
