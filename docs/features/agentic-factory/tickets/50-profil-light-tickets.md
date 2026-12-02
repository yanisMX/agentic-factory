# 50: profil light — tickets sans review par ticket

Status: done
Blocked by: None
Security boundary: no

## Ce que livre ce ticket
Une petite fonctionnalité de 3 tickets coûte environ 19 passages d'agents. La moitié est de la cérémonie : une review opus par ticket, l'architecte, les phases de fin. Demandé par l'utilisateur le 2026-12-02 (« comment alléger le process pour que des petits projets soient rapidement créés »).

Une ligne `Profile: light` dans `spec.md` choisit le profil léger de la fonctionnalité. Sans cette ligne, le profil est `full` et rien ne change.

En profil `light` :
- un ticket passe de `code` à `done`, sans review par ticket ;
- un ticket `Security boundary: yes` garde sa review de sécurité : `code → security-review → done` ;
- le garde « note d'architecture » (F-009) ne s'applique pas : le plan tient dans `spec.md`, sans `architecture.md`.

Les garanties restent : tests rouges d'abord, tests du commit rouge intouchables, configuration inchangée, `make check` vert, seul `advance` commite, 3 refus → `blocked`.

Une valeur inconnue (`Profile: lite`) est refusée : une faute de frappe ne doit pas choisir un profil en silence.

## Critères
1. `Profile: light` : un passage vert accepté mène le ticket à `done`.
2. `Profile: light` et `Security boundary: yes` : le passage vert mène à `security-review`.
3. Sans ligne `Profile` : le passage vert mène à `review`, comme avant.
4. `Profile: light` : un fichier source hors plan, sans `architecture.md`, n'est pas refusé.
5. `Profile: lite` : erreur qui nomme la valeur et les valeurs permises.

Source : demande de l'utilisateur, 2026-12-02.
