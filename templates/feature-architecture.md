# Architecture : <fonctionnalité>

Status: draft
Spec : [spec.md](spec.md)

## Plan
Les étapes de construction et l'ordre des tickets.

## Interfaces
Modules créés ou modifiés, leurs signatures et les formes de données.

Fichiers de squelette autorisés pour le test writer :

```factory-skeleton
src/<module>.py
```

## Seams
Les interfaces publiques par lesquelles passent les tests.

## Menaces
Modèle de menaces selon le skill security-threat-model : actifs, points d'entrée, frontières de confiance, menaces, protections et leurs tests. Les tickets qui franchissent une frontière portent `Security boundary: yes`.

## Changements d'architecture
Écarts entre ce plan et le code, notés par le software engineer à chaque ticket.

## Questions ouvertes
Décisions en attente, chacune avec une recommandation.
