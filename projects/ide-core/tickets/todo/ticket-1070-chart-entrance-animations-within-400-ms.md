---
id: ticket-1070
title: "Chart entrance animations within 400 ms, transform and opacity only"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-02
---

# ticket-1070 — Des apparitions de graphiques de 400 ms au plus, en `transform` et `opacity`

## Objectif

Que l'apparition des graphiques des Statistiques suive la règle de mouvement commune : 400 ms au plus, et
seulement `transform` et `opacity`.

## Contexte

Audit d'interface du 02/12 (règle 06 de `design/regles/regles-ui.md` : « 400 ms au plus pour un grand
déplacement », « seulement `transform` et `opacity` », « la sobriété aux outils »). `frontend/src/index.css`
(ticket-735) déclare :
- `.anim-pousse` (barres de `design/charts/TimeBars.tsx`) : 900 ms ;
- `.anim-devoile` (courbes de `design/charts/TimeLines.tsx`) : 1 300 ms, en animant `clip-path` ;
- `.anim-ouvre` (anneau de `design/charts/Donut.tsx`) : 1 200 ms.

Le bloc `prefers-reduced-motion` qui les coupe est déjà là et reste. Les animations du Bureau (sprites, en
paliers) ne sont pas concernées : ce sont des boucles d'état, pas des entrées.

## Solution proposée

- `.anim-pousse` et `.anim-ouvre` : 300 ms au plus, mêmes images clés.
- `.anim-devoile` : remplacer le `clip-path` par une entrée en `transform` (`scaleX` depuis la gauche,
  `transform-origin: left`) ou en `opacity`, 300 ms au plus.

## Critères d'acceptation

- [ ] Dans `frontend/src/index.css`, les règles `.anim-pousse`, `.anim-devoile` et `.anim-ouvre` déclarent chacune
  une durée de 400 ms ou moins.
- [ ] Les images clés utilisées par `.anim-devoile` n'animent plus `clip-path` : seulement `transform` et/ou
  `opacity`.
- [ ] Le bloc `@media (prefers-reduced-motion: reduce)` qui met ces trois classes à `animation: none` est conservé.
- [ ] Le diff ne modifie aucun fichier sous `backend/` ni sous `frontend/src/components/BureauView/`.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Aucun test ne lit ces durées ; la vérification se fait à l'œil dans la vue Statistiques.
