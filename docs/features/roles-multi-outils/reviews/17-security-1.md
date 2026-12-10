**Result:** done
**Wrote:** rien (revue en lecture seule). Je n'ai changé aucun fichier du dépôt. `docs/journal.md` était déjà modifié avant mon passage. Les copies faites dans le scratchpad sont supprimées.
**Summary:** J'ai revu le ticket 17, du commit rouge 6121d40 au commit vert 8229972, dans `factory/` (11 fichiers). J'ai suivi chaque point d'entrée touché :
- `roles set` et `roles reset` (C1, C13) ;
- `vault.set_config` ;
- l'empreinte de `.codex/` et `.agents/` (`next` et le garde-fou) ;
- `launch.from_env`, `SocketLauncher._exchange`, `parse_reply` (C14, C15) ;
- `runner.drain`.

Les 5 critères ont chacun un test. `tests/test_ecriture_sure.py` passe : 42 tests verts. J'ai rejoué une mutation que la review 17-1 n'avait pas faite. Dans une copie hors du dépôt, j'ai remis un délai par `recv` dans `_exchange`, sans échéance totale. Le test `test_note_10_echange_avec_un_courtier_qui_goutte_a_goutte_a_une_echeance_totale` passe alors au rouge. J'ai aussi vérifié par un essai la course sur le dossier `.factory`, décrite dans le premier constat ci-dessous. Je n'ai trouvé aucun bloquant : la course exige un processus hostile qui tourne en même temps que `roles set`, et c'est le risque résiduel déjà accepté sous C13 (orphelin par `setsid`).

Status: clean

**Findings:**

## Sécurité
- [minor] [path] factory/roles_store.py:69 et factory/safe_io.py:47-48 : la course sur le dossier est réelle. Je l'ai vérifiée par un essai hors du dépôt. Après le contrôle `path.parent.is_symlink()`, j'ai remplacé `.factory` par un lien vers un autre dossier, pendant `tomllib.loads`. `roles set developer codex --project` a alors rendu 0 et a écrit `config.toml` dans la cible du lien. Le risque : un processus de l'agent qui survit au passage peut viser `~/.codex/`. Il écrit alors un `~/.codex/config.toml` dont il choisit le contenu (l'ancien texte de `.factory/config.toml` est gardé), par exemple pour couper le bac à sable de Codex au passage suivant. Ce constat reste mineur pour deux raisons. Il faut un processus concurrent, ce qui est le risque résiduel déjà accepté sous C13. Et le critère 2 vise le fichier, qui, lui, est bien protégé. La correction : ouvrir `.factory` par `os.open(..., O_NOFOLLOW | O_DIRECTORY)`, puis créer le temporaire et faire `os.replace` avec `dir_fd`. Sinon, il faut au moins corriger le texte de C13.
- [minor] [missing-mitigation] docs/features/roles-multi-outils/architecture.md:551 : C13 dit « l'écriture ne suit jamais un lien posé entre le contrôle et l'écriture ». C'est vrai pour le fichier et faux pour le dossier `.factory` (constat précédent). Le modèle de menaces affirme donc plus que ce que le code garantit. Il faut préciser la phrase, ou corriger le code.
- [minor] [cost] factory/gitops.py:170-183 : le plafond de `CLI_MAX_FILES` compte les fichiers et les liens vers des dossiers, mais pas les dossiers ordinaires. Un agent peut créer des millions de dossiers vides sous `.codex/` sans atteindre le plafond, et le parcours de `next` et du garde-fou devient alors très long. Le seul effet est une lenteur de la machine locale. La correction : compter aussi `dirnames` dans `files`.
- [minor] [hardening] factory/gitops.py:177-178 : `lstat()` et `is_file()` sont appelés hors de tout `try`. Un fichier retiré pendant le parcours lève une `OSError` non rattrapée, et `next` ou `advance` affichent une trace d'erreur au lieu d'un refus nommé. Rien n'est contourné : l'exception arrête le passage.

**Open questions:**
1. Faut-il fermer la course sur le dossier `.factory` dans un ticket de suivi (ouverture par descripteur et `dir_fd`), ou accepter le risque en corrigeant seulement C13 ? Je recommande un petit ticket de suivi `Security boundary: yes`. La primitive permet de réécrire `~/.codex/config.toml`, et la correction tient en une dizaine de lignes dans `safe_io.write_text_atomic` (paramètre `no_follow_parent`).
2. Faut-il que `roles set` et `roles reset` refusent d'écrire quand un verrou de délégation est tenu (`lock`) ? Je recommande oui. C'est une défense en profondeur peu coûteuse : elle retire le cas d'un passage délégué qui court en même temps que l'écriture de la table.
