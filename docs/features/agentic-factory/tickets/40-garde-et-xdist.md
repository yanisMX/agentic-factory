# 40: le garde lance la suite en parallèle

Status: draft
Blocked by: None
Security boundary: no

> **Remplacé le 2026-12-04** par le ticket 03 (garde parallèle) de la fonctionnalité `v2`. Ne pas lancer ce ticket.

## Ce que livre ce ticket
Le projet kanban-agent lance `pytest -n auto` (pytest-xdist) depuis le 2026-11-29 : `make check` passe de ~6 min à ~1 min 20. Le garde de l'usine relance la suite avec son plugin (`factory/pytest_plugin.py`), qui ne gère pas xdist : chaque `advance` tourne en série, ~6 min, et devient l'étape la plus longue d'un passage.

- Le plugin collecte les résultats par identifiant de test depuis les workers xdist (côté contrôleur), y compris le marqueur `factory_green_ok` et la raison d'échec.
- Le garde passe `-n auto` quand pytest-xdist est installé dans le projet, sinon il reste en série.

## Critères
1. Avec xdist, le verdict du garde (tests rouges, raisons, marqueurs) est identique à celui de la série, sur un projet d'essai avec un test rouge, un vert marqué et un vert non marqué.
2. Sans xdist installé, le garde marche comme aujourd'hui.

Source : rétrospective de comptes (kanban-agent), 2026-11-30.
