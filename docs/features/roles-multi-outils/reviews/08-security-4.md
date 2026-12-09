**Result:** done
**Wrote:** rien. C'est une revue en lecture seule. J'ai supprimé ma copie de test, `/private/tmp/claude-501/s/852744241382/scratchpad/sec08c4`. L'arbre de travail n'a pas changé : seul `/Users/yanismohamed/dev/agentic-factory/docs/journal.md` était déjà modifié avant mon passage.
**Summary:** J'ai relu le modèle de menaces (C12 et C13, point d'entrée 4) et le diff depuis 08-security-3 (`c2dd1c9..HEAD`). Ce diff touche `factory/advance.py`, `factory/snapshot.py`, `factory/delegate.py` et 5 nouveaux tests dans `tests/test_advance_passage_delegue.py`. Le trou bloquant de 08-security-3 est fermé de deux façons :
- un compteur de refus « quota » sans tentative, au plus 3, est écrit par `advance` dans `.git/factory/quota_refusals.json`, que le hook protège ;
- `prepare` refuse une délégation imbriquée.
Le compteur revient à 0 quand une tentative est comptée ou qu'un passage est accepté. `next` ne le remet pas à 0, et l'agent ne peut donc pas le remettre à 0. `mockup` et `final` restent hors du plafond. J'ai vérifié dans `_advance_feature` que leurs refus ne comptent jamais de tentative : le plafond n'y protège donc rien.
J'ai lancé les tests dans une copie `git archive`, qui importe bien son propre `factory`. `tests/test_advance_passage_delegue.py` et `tests/test_delegate.py` donnent 73 passed. J'ai ensuite rejoué une mutation : j'ai retiré `set_quota_refusals(..., free + 1)`, et 4 des 5 tests 08-3 sont passés au rouge.

**Findings:**

## Sécurité
- [minor] [bypass] `factory/advance.py:126-133` : le faux `quota` de C12 reçoit maintenant au plus 3 refus sans tentative avant qu'une tentative soit comptée. Cela vaut aussi quand l'usine l'écrit elle-même, à travers un `factory delegate` lancé par l'agent. Le plafond de tentatives s'applique donc en un nombre borné de passages. La mutation sur l'incrément met les tests au rouge. Je ne trouve pas d'autre chemin de contournement.
- [minor] [hardening] `factory/snapshot.py:80-92` : un `quota_refusals.json` corrompu ou mal typé est lu comme 0. Seule l'usine écrit ce fichier, sous `.git/factory/` protégé par le hook. Pour un agent agy ou codex délégué, cette protection dépend des hooks du ticket 09, comme pour `snapshot.json` : ce n'est pas un trou nouveau. Aucune action requise dans ce ticket.

Status: clean

**Open questions:** None
