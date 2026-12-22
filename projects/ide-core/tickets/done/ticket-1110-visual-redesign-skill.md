---
id: ticket-1110
title: "A skill describes how a visual redesign goes from three boards to tickets"
type: docs
status: done
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 0.25
created: 2026-12-22
---

# ticket-1110 — Un skill décrit la refonte graphique, des planches aux tickets

## Objectif

Qu'une session ouverte sur une autre machine ou un autre compte mène une
refonte graphique de la même façon : trois planches, un choix, une maquette
complète, des fiches vérifiées dans le code, une file, un contrôle à l'écran.

## Contexte

La méthode a servi pour huit applis entre le 15/12 et le 22/12. Elle n'était
écrite nulle part dans le dépôt : elle vivait dans la mémoire d'une session,
sur un seul poste. Un clone neuf ne la connaissait pas, alors que `CLAUDE.md`
demande qu'un clone dispose de tout ce qui sert au développeur.

## Ce qui est fait

Fait **à la main** : `.claude/` se refuse en écriture aux agents du pipeline.

- `.claude/skills/refonte-graphique/SKILL.md` : les cinq étapes, les pièges
  rencontrés et ce que le skill ne fait pas.
- `CLAUDE.md` : `refonte-graphique` ajouté à la liste « Skills disponibles ».
  **Ce ticket autorise cette modification de `CLAUDE.md`, et elle seule.**

## Critères d'acceptation

- [x] `.claude/skills/refonte-graphique/SKILL.md` existe, avec `name` et
      `description` dans son frontmatter.
- [x] `CLAUDE.md` cite `refonte-graphique` dans « Skills disponibles ».
- [x] Le diff de `CLAUDE.md` ne change que cette liste.

## Ce que ça ne fait pas

- Ne rend pas le skill visible aux agents du produit : ils ne voient que ceux
  que leur rôle déclare dans `agents.json`.
- Ne décrit pas les goûts d'un utilisateur : ils restent dans la mémoire de
  ses sessions.
- Ne touche pas `design-ui`.
