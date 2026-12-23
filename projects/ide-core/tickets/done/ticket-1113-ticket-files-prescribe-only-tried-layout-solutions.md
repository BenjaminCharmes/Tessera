---
id: ticket-1113
title: "A ticket file prescribes a layout solution only once it has been tried and measured"
type: docs
status: done
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 0.1
created: 2026-12-23
---

# ticket-1113 — Une fiche ne prescrit une mise en page qu'après l'avoir essayée

## Objectif

Qu'une fiche de ticket ne dicte plus au codeur une technique de mise en page
que personne n'a vue fonctionner.

## Contexte

Le pipeline applique une fiche à la lettre et l'approuve sur ses critères,
sans voir l'écran. Le 23/12/2026, deux fiches de correction écrites après un
contrôle visuel prescrivaient une solution non essayée : les deux runs ont été
approuvés en un tour et les deux correctifs étaient faux à l'écran (curio 182,
vigie 159). Ils ont été repris à la main. Le même jour, quatre fiches écrites
après essai et mesure de leur solution dans un worktree sont passées en un
tour, conformes à l'écran (devinoo 236 à 239).

La règle n'était écrite nulle part : `new-ticket` parle des critères, pas de
la section « Solution proposée ».

## Ce qui est fait

Fait **à la main** : `.claude/` se refuse en écriture aux agents du pipeline.

- `.claude/skills/new-ticket/SKILL.md` : section « Une solution prescrite a
  été essayée ».
- `.claude/skills/refonte-graphique/SKILL.md` : renvoi à cette règle à
  l'étape des fiches, et deux pièges de mise en page rencontrés.

## Critères d'acceptation

- [x] `.claude/skills/new-ticket/SKILL.md` porte une section « Une solution
      prescrite a été essayée ».
- [x] `.claude/skills/refonte-graphique/SKILL.md` renvoie au skill
      `new-ticket` pour une fiche de correction née du contrôle à l'écran.
- [x] Le diff ne modifie aucun `CLAUDE.md`.

## Ce que ça ne fait pas

- Aucun contrôle mécanique : rien ne refuse une fiche dont la solution n'a
  pas été essayée.
- Le pipeline ne regarde toujours pas l'écran ; le contrôle visuel après une
  file reste à la charge de la session.
