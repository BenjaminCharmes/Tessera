---
id: ticket-1075
title: "Drop the 10 px text size: text-micro becomes the 11 px caption"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-02
---

# ticket-1075 — Retirer la taille de 10 px : `text-micro` devient la légende de 11 px

## Objectif

Que le plus petit texte du cockpit soit la légende de 11 px de la charte, et que la taille de 10 px ne puisse plus
revenir.

## Contexte

Audit d'interface du 02/12, décision de Benjamin le jour même (« densité ») : garder le corps à 13 px, mais retirer
`text-micro`. `frontend/src/index.css` déclare `--text-micro: 0.625rem` (10 px) dans son `@theme` ; la charte
`projects/ide-core/memory/design.md` ne connaît pas cette taille (sa plus petite est la « légende », 11 px, soit
`text-mini`). C'est pourtant la taille la plus fréquente du cockpit : environ 143 usages dans 64 fichiers
(rail, cartes, pastilles, filtres, en-têtes de salle du Bureau). `frontend/src/design/coherence.test.ts` interdit
déjà les tailles arbitraires (`text-[10px]`).

## Solution proposée

- Remplacer mécaniquement `text-micro` par `text-mini` dans `frontend/src/**/*.ts(x)` hors tests.
- Retirer `--text-micro` et `--text-micro--line-height` du `@theme` de `index.css`.
- Ajouter à `coherence.test.ts` un test qui échoue si un fichier `.ts` ou `.tsx` hors tests contient `text-micro`.

## Critères d'acceptation

- [ ] `frontend/src/index.css` ne déclare plus `--text-micro` ni `--text-micro--line-height`.
- [ ] `frontend/src/design/coherence.test.ts` contient un test qui parcourt les `.ts` et `.tsx` de `src/` hors
  `*.test.*` et échoue sur la classe `text-micro`.
- [ ] Le diff remplace `text-micro` par `text-mini` dans les fichiers qui la portaient, dont
  `components/Sidebar/NavRail.tsx`, `components/Sidebar/TicketCard.tsx` et `design/ui/PuceFiltre.tsx`.
- [ ] Le diff ne modifie aucun fichier sous `backend/`.

## Dépendances

Aucune. À lancer avant ticket-1076, qui touche les mêmes composants.

## Estimation

Une journée.

## Risques

Les libellés sous les postes du Bureau et ceux du rail gagnent un pixel : un nom long peut passer à la ligne ou
se tronquer. À regarder sur capture après la file.
