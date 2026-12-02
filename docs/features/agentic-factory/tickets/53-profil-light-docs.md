# 53: profil light — orchestration et documentation

Status: done
Blocked by: 50, 51, 52
Security boundary: no

## Ce que livre ce ticket
Les tickets 50 à 52 livrent la mécanique du profil light. L'orchestrateur et l'utilisateur doivent savoir quand le choisir et comment le mener :

- `skills/factory-run/SKILL.md` : une section « Light profile » (quand le choisir, plan unique dans `spec.md` sans architecte ni `design.md`, une seule validation, revue finale, pas d'intégrateur ni de rétrospective) ;
- `skills/pipeline/ARTIFACTS.md` : les phases du profil light et `reviews/final-review.md` ;
- `skills/to-spec/SKILL.md` : la ligne `Profile: light` et la section de plan ;
- `README.md` : `factory init --light` et le profil light.

## Critères
1. Chaque fichier nomme `Profile: light` ; la skill et le contrat nomment `final-review`.
2. La skill et le README nomment `init --light`.
3. La skill dit quand choisir `full`.

Source : demande de l'utilisateur, 2026-12-02.
