---
id: ticket-1095
title: "Keyboard focus is visible on searches, filter selects and project cards, and scrolling code blocks can be reached with Tab"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: ["ticket-1094"]
estimated_days: 1
created: 2026-12-04
---

# ticket-1095 — Un contour de focus partout, des blocs défilants atteignables

## Objectif
Qu'au clavier on voie toujours où l'on est, et qu'un bloc qui défile horizontalement se
parcoure sans souris. Audit du 02/12 (I2, I4) et son relevé « après la file ».

## Contexte
- Les boutons ont un contour par l'utilitaire `focus-violet` (`frontend/src/index.css`).
  Les champs n'ont que leur bordure au focus, invisible sur fond sombre :
  recherche et tri de Projets (`frontend/src/components/ProjetsView/BarreProjets.tsx`),
  recherche et quatre sélecteurs des tickets (`frontend/src/components/Sidebar/BarreDeFiltres.tsx`),
  et la carte de projet, focusable (`tabIndex={0}`), sans contour
  (`frontend/src/components/ProjetsView/ProjetCarte.tsx`).
- axe `scrollable-region-focusable` : blocs `pre` du rendu Markdown
  (`frontend/src/components/Editor/MarkdownView.tsx`), bloc `pre` des services
  (`frontend/src/components/Sidebar/PanneauServices.tsx`), tableau des runs récents
  (`frontend/src/components/StatsView/RecentRuns.tsx`, `div` `overflow-x-auto`).

## Solution proposée
`focus-violet` sur ces champs, sélecteurs et sur la carte ; `tabIndex={0}` et un nom
(`aria-label`, ou `role="region"` avec `aria-label`) sur chaque bloc défilant cité.

## Critères d'acceptation
- [ ] Le diff ajoute `focus-violet` à l'`input` et au `select` de `BarreProjets.tsx`, à l'`input` et aux `select` de `BarreDeFiltres.tsx`, et à l'`article` de `ProjetCarte.tsx`
- [ ] Un test de `MarkdownView` rend un bloc de code et vérifie que son `pre` a `tabIndex` 0 et un nom accessible
- [ ] Le diff donne `tabIndex={0}` et un `aria-label` au `pre` de `PanneauServices.tsx` et au conteneur `overflow-x-auto` de `RecentRuns.tsx`
- [ ] Les tests existants de ces composants passent sans changement de leurs assertions

## Ce que ça ne fait pas
Ne change pas l'ordre de tabulation ni les couleurs. Le saut de titre du Bureau
(`heading-order`, relevé le 02/12) se revérifie à la main après la file : ticket à part s'il
existe encore.
