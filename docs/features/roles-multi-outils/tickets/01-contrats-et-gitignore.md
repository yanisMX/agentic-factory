# 01: contrats d'imports et dossier .factory ignoré

Status: in-progress
Blocked by: None
Spec stories: 8, 15
Security boundary: yes
Kind: tooling

## What to build
Poser les règles qui gardent la fonctionnalité saine avant d'écrire son code. Les nouveaux modules purs (table des rôles, prompt, adaptateurs d'outil) ne peuvent faire aucune entrée-sortie, et seul le module de lancement peut ouvrir un socket. Le dossier `.factory/` (réglages locaux, rapports, flux bruts des CLI) est ignoré par Git dans le dépôt de l'usine et dans les gabarits de projet `python`, `site` et `socle`.

## Acceptance criteria
- [ ] 1. `make check` refuse un import de `subprocess`, `os`, `socket`, `pathlib`, `io` ou `tempfile` dans `factory.roles`, `factory.prompt` ou le paquet `factory.tools`.
- [ ] 2. `make check` refuse un import de `socket` dans tout module de `factory` sauf `factory.launch`.
- [ ] 3. Le `.gitignore` de l'usine et ceux posés par `factory init` (profils full, light, site, socle) listent `.factory/` ; `git check-ignore .factory/x` réussit dans un projet neuf.
- [ ] 4. `make check` reste vert sur le dépôt actuel.

## Seams under test
Contrats import-linter (par `make check` sur un module fautif temporaire) ; `factory init` dans un dépôt temporaire.

## Notes
Architecture : section « Ordre des tickets », menaces C1 à C20 (chaîne de contrôle). Les modules visés n'existent pas encore : les contrats s'écrivent pour eux, le ticket 02 crée les squelettes.
