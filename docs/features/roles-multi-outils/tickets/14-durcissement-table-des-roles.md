# 14: durcissement de la table des rôles

Status: in-progress
Blocked by: 03
Spec stories: 1, 2, 3
Security boundary: yes
Kind: tooling

## What to build
Corriger les points mineurs laissés par les reviews 03-2 et 03-security-1 sur `factory roles`. Chaque refus passe par la CLI, affiche « Refusé : … », renvoie 1 et laisse les fichiers inchangés.

## Acceptance criteria
- [ ] 1. Une durée de rôle au-dessus de 1440 minutes (24 h) est refusée, par `roles set` et à la lecture d'un fichier.
- [ ] 2. `roles set` et `roles reset` refusent d'écrire quand le fichier cible est un lien symbolique, et la cible du lien reste inchangée.
- [ ] 3. Un `config.toml` qui n'est pas du TOML valide, pas en UTF-8 ou illisible donne « Refusé : … » avec le nom du fichier, sans traceback, par `factory roles` et par `factory next`.
- [ ] 4. `roles reset` d'un rôle écrit sous une forme non reconnue (table en ligne sous `[roles]`) est refusé, et le fichier reste inchangé. `roles set` sur cette forme est refusé aussi.
- [ ] 5. Un modèle ou un effort lu dans un fichier qui n'est pas une chaîne (par exemple `model = 5`) est refusé.
- [ ] 6. `--project` donné avant et après `set` (ou `reset`) avec deux chemins différents est refusé.
- [ ] 7. `vault.set_config` refuse une valeur qui contient un caractère de contrôle.
- [ ] 8. Le test du tiret en tête couvre l'effort avec une valeur admise par l'outil (par exemple `-high` remplacé par un effort préfixé qui ne serait refusé que par le motif).
- [ ] 9. L'entrée du ticket 04 dans `architecture.md` est sous « Changements d'architecture », après celles du ticket 03.

## Seams under test
CLI (`factory.cli.main`) avec un `XDG_CONFIG_HOME` temporaire ; `roles.resolve`, `roles.validate`, `vault.set_config`.

## Notes
Reviews `reviews/03-2.md`, `reviews/03-security-1.md` et `reviews/04-2.md`. Le maximum de 24 h est la recommandation de la revue de sécurité ; il est noté à la menace C13 de `architecture.md`. Le ticket 06 convertit la durée en secondes : il attend ce ticket.
