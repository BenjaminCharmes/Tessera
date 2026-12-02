---
id: ticket-1078
title: "Bureau titles start at h2, and the ticket board scroll area is a focusable region"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-02
---

# ticket-1078 — Les titres du Bureau partent du `h2`, et la zone qui défile du tableau des tickets est une région focalisable

## Objectif

Corriger les deux échecs axe restants après la file 1067 à 1074 : l'ordre des titres du Bureau, et la zone qui
défile horizontalement du tableau des tickets, inatteignable au clavier.

## Contexte

Audit d'interface du 02/12, mesures « après » :
- axe `heading-order` sur Supervision (Bureau) : depuis ticket-1067, chaque vue a un `h1` ; les titres des salles
  (`components/BureauView/Salle.tsx`), des pièces (`Piece.tsx`), de « À toi » (`ColonneAToi.tsx`) et d'« Agent
  choisi » (`PanneauAgentChoisi.tsx`) sont des `h3`, sans `h2` entre eux ;
- axe `scrollable-region-focusable` sur le tableau des tickets : le conteneur
  `flex-1 flex overflow-x-auto overflow-y-hidden` de `components/KanbanView/index.tsx` défile à l'horizontale
  (la colonne « Faits » sort de la fenêtre sous 1 440 px) mais ne prend pas le focus.

## Solution proposée

- Dans les quatre composants du Bureau cités, les titres de premier niveau passent de `h3` à `h2` (un éventuel `h4`
  dessous passe à `h3`), sans changer leur style.
- Le conteneur qui défile de `KanbanView` reçoit `tabIndex={0}`, `role="region"` et
  `aria-label="Colonnes du tableau"`, et un contour au focus (`focus-violet`).

## Critères d'acceptation

- [ ] `components/BureauView/Salle.tsx`, `Piece.tsx`, `ColonneAToi.tsx` et `PanneauAgentChoisi.tsx` ne rendent plus de
  `h3` pour leur titre de premier niveau, mais un `h2` ; les tests du Bureau qui cherchent ces titres vérifient
  `level: 2` (au moins `Salles.test.tsx`).
- [ ] Dans `components/KanbanView/index.tsx`, le conteneur `overflow-x-auto` porte `tabIndex={0}`,
  `role="region"` et `aria-label="Colonnes du tableau"` ; un test de `KanbanView.test.tsx` le trouve par
  `getByRole("region", { name: "Colonnes du tableau" })`.
- [ ] Le diff ne modifie aucun fichier sous `backend/`.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Aucun visuel : seuls les niveaux de titres changent.
