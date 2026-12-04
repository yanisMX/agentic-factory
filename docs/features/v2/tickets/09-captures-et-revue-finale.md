# 09: captures d'écran et revue finale en trois sections

Status: ready
Blocked by: 01, 08
Security boundary: no

## Ce que livre ce ticket
Une commande de l'usine rend les pages principales avec Playwright, en mobile (390 px) et en bureau (1440 px), dans un dossier ignoré par git. Elle sert à montrer la maquette et à la revue finale. La revue finale a trois sections : code et sécurité ; interface, avec l'audit de la skill `unslop` ; accessibilité WCAG AA (contrastes, clavier, focus visible, libellés). Les défauts bloquants des trois sections mènent au ticket de correction groupé, sans nouvelle validation.

User stories : 47, 49, 50.

## Critères
1. Sur un projet posé par `init --site`, la commande produit une capture mobile et une capture bureau par page principale. (critère 31)
2. Le dossier des captures est ignoré par git. (critère 31)
3. Une revue finale sans l'une des trois sections est refusée. (critère 32)
4. Un défaut bloquant d'interface ou d'accessibilité mène au ticket de correction groupé. (critère 32)
