---
id: ticket-1079
title: "Markdown view centred in the reading pane"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-02
---

# ticket-1079 — La vue Markdown centrée dans le panneau de lecture

## Objectif

Que le texte d'un ticket ou d'une ADR ouvert se lise au milieu du centre, et non collé à gauche avec la moitié
droite vide.

## Contexte

Audit d'interface du 02/12, après ticket-1072 : `components/Editor/MarkdownView.tsx` limite le contenu à
`max-w-[75ch]` (566 px), mais ce conteneur n'est pas centré ; à 1 920 px, toute la moitié droite du centre reste
vide.

## Solution proposée

Ajouter `mx-auto` au conteneur `max-w-[75ch]` de `MarkdownView.tsx`.

## Critères d'acceptation

- [ ] Dans `components/Editor/MarkdownView.tsx`, l'élément qui porte `max-w-[75ch]` porte aussi `mx-auto`.
- [ ] Un test de `MarkdownView.test.tsx` vérifie que le conteneur du contenu porte `max-w-[75ch]` et `mx-auto`.
- [ ] Le diff ne modifie aucun fichier sous `backend/`.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Aucun.
