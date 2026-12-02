# 54: publication — README anglais et licence MIT

Status: done
Blocked by: 53
Security boundary: no

## Ce que livre ce ticket
Le dépôt devient public sur GitHub. Le public et beaucoup de recruteurs ne lisent pas le français, et le code n'a pas de licence : personne n'a le droit de le réutiliser.

- `README.md` en anglais : le problème, les garanties, un schéma des phases (Mermaid), les profils `full` et `light`, l'installation, l'usage, la preuve (contournements tentés, tous refusés), le développement.
- `README.fr.md` : le README français actuel, lié depuis le README anglais.
- `LICENSE` : MIT pour le code de l'usine ; les skills reprises gardent leur licence (`LICENSES/`).

## Critères
1. `LICENSE` est la licence MIT, 2026.
2. `README.md` est en anglais, contient un schéma Mermaid, lie `README.fr.md`, `LICENSE` et la liste des contournements.
3. Les deux README expliquent l'usage : `/factory-run`, la racine du projet, `install.sh`, `factory init`, `make check`, `Profile: light`.

Source : demande de l'utilisateur, 2026-12-02 (licence MIT choisie).
