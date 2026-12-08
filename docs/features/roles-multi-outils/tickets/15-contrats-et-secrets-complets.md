# 15: contrats d'imports et secrets ignorés, au complet

Status: in-progress
Blocked by: 13
Spec stories: 8, 15
Security boundary: yes
Kind: tooling

## What to build
Finir le durcissement du ticket 13, d'après les reviews 13-1 et 13-security-1 : les modules réseau et d'évasion encore admis, les variantes de `.env` dans tous les gabarits d'`init`, et des tests de refus qui nomment le contrat cassé.

## Acceptance criteria
- [ ] 1. `make check` refuse un import de `smtplib`, `ftplib`, `poplib`, `imaplib`, `xmlrpc` ou `webbrowser` dans tout module de `factory` sauf `factory.launch`.
- [ ] 2. `make check` refuse un import de `importlib`, `ctypes` ou `concurrent` dans `factory.roles`, `factory.prompt` et le paquet `factory.tools`.
- [ ] 3. Chaque test de refus de contrat vérifie, dans la sortie de `lint-imports`, le nom du contrat cassé, pas seulement un code de sortie non nul.
- [ ] 4. Le cas réseau de `machine.py` est remplacé par un module que `roles` et `tools` n'importent pas, pour prouver le contrat réseau seul.
- [ ] 5. `launch` peut importer un sous-module réseau (`import urllib.request`), et un test le garde.
- [ ] 6. Les `.gitignore` posés par `factory init` pour chaque profil (full, light/python, site, socle) ignorent `.env` et `.env.*` ; un test `git check-ignore` par profil le prouve.
- [ ] 7. `make check` reste vert sur le dépôt actuel.

## Seams under test
Contrats import-linter (sortie de `lint-imports` sur un module fautif temporaire) ; `factory init` dans un dépôt temporaire, par profil.

## Notes
Reviews `reviews/13-1.md` et `reviews/13-security-1.md`. La fonction native `open()` reste hors de portée d'un contrat d'imports : hors périmètre.
