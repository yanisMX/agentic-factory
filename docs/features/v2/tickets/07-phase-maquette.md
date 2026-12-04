# 07: phase maquette avant les tickets

Status: ready
Blocked by: 05
Security boundary: no

## Ce que livre ce ticket
La spec d'un site contient une section « Direction visuelle » de 5 lignes : produit, caractère, univers, moment fort, signature (skill `frontend-design`). Après la spec, une phase de fonctionnalité `mockup` : le développeur construit les pages React avec shadcn/ui et des données fictives, sans backend. Le « oui » de l'utilisateur sur la spec, la maquette et les tickets ouvre les tickets. La maquette devient l'interface du site.

User stories : 4, 45, 46, 48.

## Critères
1. Spec sans « Direction visuelle » : `factory next` refuse de passer à la maquette et nomme la section. (critère 29)
2. Après la spec, `factory next` demande la maquette. (critère 30)
3. Les tickets ne démarrent qu'après la validation de la spec, de la maquette et des tickets. (critère 30)
