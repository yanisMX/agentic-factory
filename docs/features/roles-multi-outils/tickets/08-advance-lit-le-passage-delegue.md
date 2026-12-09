# 08: advance lit le passage délégué

Status: in-progress
Blocked by: 06
Spec stories: 10, 12, 16
Security boundary: yes

## What to build
`factory advance` reste le seul juge et reçoit l'issue du passage délégué par un fichier « passage en attente », écrit par `factory delegate` après la fin de la CLI et lié au HEAD de l'instantané. Il en tire l'usage du passage (lignes du commit), refuse en comptant une tentative un passage interrompu, et refuse sans commit ni tentative un passage arrêté par un quota.

## Acceptance criteria
- [ ] 1. Passage réussi sans `--tokens` ni `--duration-ms` : le commit d'`advance` porte `Factory-Tokens` et `Factory-Duration-Ms` du passage ; `factory stats` les compte par outil. Des jetons inconnus restent absents (« inconnu »). (spec critère 8)
- [ ] 2. Passage terminé par la durée maximale ou une erreur : `advance` refuse avec « passage délégué interrompu » et compte la tentative, même si le garde-fou passerait. (spec critère 11)
- [ ] 3. Passage arrêté par un quota : `advance` refuse sans commit et sans compter de tentative, avec « quota épuisé : attendre ou factory delegate --tool ». (spec critère 9)
- [ ] 4. Un passage en attente dont le HEAD diffère de l'instantané est ignoré ; un passage en attente écrit par l'agent pendant son passage est remplacé par celui de `delegate`. (menace C12)
- [ ] 5. Le passage en attente est supprimé après lecture.

## Seams under test
CLI de l'usine (`factory delegate` puis `factory advance`) avec de faux exécutables ; `factory stats`.

## Notes
Architecture : « Passage en attente et advance » ; question ouverte 3 (usage dans le commit plutôt qu'une note).

Review 07-1 (note de la review 06-1), à appliquer ici : pour une reprise Codex, les jetons rendus sont le total cumulé du fil. Lire `Conversation.tokens` dans `conversations.json` avant que `finish` l'écrase, et écrire dans `pending` le total moins ce dernier total enregistré.

Revue 07-security-1, à appliquer ici : lire `pending/<feature>-<ticket>.json` par l'aide de lecture sûre du ticket 07 (pas de lien, fichier régulier, `O_NONBLOCK`, taille bornée). Un agent peut y poser une FIFO qui bloquerait `advance` sans limite de durée.

Revue 07-security-2, à appliquer ici : ajouter à `safe_io` une fonction `read_json_safe`, qui attrape `ValueError` et `RecursionError` (un JSON très imbriqué de moins de 1 Mio fait planter `json.loads`). L'utiliser pour `pending/*.json` et la reprendre dans `conversations._read`, avec un test de `load` sur `"[" * 500000`.
