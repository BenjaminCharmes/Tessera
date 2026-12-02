---
id: ticket-1067
title: "Skip link, one h1, landmarks, French lang and tab titles in the cockpit"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-02
---

# ticket-1067 — Lien d'évitement, un `h1`, des repères, `lang="fr"` et des titres d'onglet

## Objectif

Qu'un lecteur d'écran ou un clavier trouve la structure du cockpit : un lien « Aller au contenu », un titre
`h1` par vue, des repères qui couvrent tout le contenu, la bonne langue, et un titre d'onglet qui dit la vue.

## Contexte

Audit d'interface du 02/12 (grille commune, règles 09 et 18 de `design/regles/regles-ui.md`), mesuré par
axe-core sur les 17 écrans du cockpit :
- aucun lien « Aller au contenu » (WCAG 2.4.1) ;
- aucun `h1` sur aucun écran (axe `page-has-heading-one`) : `RegionTitle` rend des `span`, pas des titres ;
- du contenu hors de tout repère (axe `region`) : le pied du rail (cloche, réglages) est hors du `nav`, et le
  journal du bas (`BottomPanel`) n'est dans aucun repère ;
- `frontend/index.html` déclare `lang="en"` pour une interface en français ;
- le titre d'onglet reste « Tessera » quelle que soit la vue (règle 18 : « Page · Projet »).

`App.tsx` porte déjà `<main aria-label="Vue principale">` et `<aside aria-label="Panneau latéral">`.
Les libellés des destinations sont dans `GROUPES` de `components/Sidebar/NavRail.tsx`.

## Solution proposée

- `index.html` : `lang="fr"`.
- Un lien « Aller au contenu » en premier élément focalisable de `App.tsx`, invisible tant qu'il n'a pas le
  focus, qui mène au `main` (`id` + `tabIndex={-1}`).
- Un `h1` par vue, visuellement caché, qui porte le libellé de la destination active (`Projets`, `Tickets`…) ;
  exporter de `NavRail.tsx` (ou d'un petit module voisin) la correspondance panneau → libellé pour ne pas
  la recopier.
- Le rail rendu dans un `<header>` (il contient le `nav`, la cloche et les réglages) ; le journal du bas dans
  une `<section aria-label="Journal du pipeline">`.
- `document.title` vaut « <libellé de la vue> · Tessera » et suit le changement de panneau.

## Critères d'acceptation

- [ ] `frontend/index.html` déclare `<html lang="fr">`.
- [ ] `App.tsx` rend, avant le rail, un lien dont le texte est « Aller au contenu » et dont le `href` vise l'`id`
  porté par le `<main>` ; ce `<main>` a `tabIndex={-1}`. Un test de `App.test.tsx` vérifie le lien et sa cible.
- [ ] Chaque panneau rend exactement un `h1` dont le texte est le libellé de la destination active ; un test
  le vérifie pour au moins deux panneaux (par exemple `projects` et `tickets`).
- [ ] La racine de `NavRail` est un `<header>`, et `BottomPanel` est rendu dans une
  `<section aria-label="Journal du pipeline">` ; un test le vérifie avec `getByRole("banner")` et
  `getByRole("region", { name: "Journal du pipeline" })`.
- [ ] `document.title` vaut « Projets · Tessera » au démarrage sur le panneau `projects`, puis « Tickets · Tessera »
  après un clic sur la destination Tickets ; un test le vérifie.
- [ ] Le diff ne modifie aucun fichier sous `backend/`.

## Dépendances

Aucune. ticket-1068 touche aussi `NavRail.tsx` (rôles des destinations) : le lancer après celui-ci.

## Estimation

Une journée.

## Risques

Les tests qui cherchent `getByRole("main")` ou comptent les titres peuvent bouger : les adapter, pas les
supprimer.
