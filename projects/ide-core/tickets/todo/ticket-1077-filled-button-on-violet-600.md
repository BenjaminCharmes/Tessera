---
id: ticket-1077
title: "Filled button on violet-600 so its white label reaches 4.5:1"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-02
---

# ticket-1077 — Le bouton plein sur `violet-600`, pour que son texte blanc atteigne 4,5:1

## Objectif

Que le libellé blanc du bouton plein (l'action principale d'une vue) se lise à 4,5:1 au moins, au repos comme au
survol.

## Contexte

Audit d'interface du 02/12 : blanc sur `violet-500` (#8e51ff) mesure 4,40:1, sous le seuil WCAG 1.4.3 (boutons
« Fait » des Rituels, actions principales des modales). Benjamin a choisi le 02/12 de passer le fond à
`violet-600` (environ 5,9:1), dans `frontend/src/design/ui/Button.tsx` seulement. Le survol actuel
(`hover:bg-violet-400`) est encore plus clair, donc encore plus bas.

## Solution proposée

Dans `VARIANTES.plein` de `design/ui/Button.tsx` : `bg-violet-600 text-white hover:bg-violet-700`. Rien d'autre :
le violet reste un fond (ADR-026), et les autres usages de `bg-violet-500` (barres d'identité, onglet actif) ne
portent pas de texte blanc.

## Critères d'acceptation

- [ ] `VARIANTES.plein` de `frontend/src/design/ui/Button.tsx` vaut `bg-violet-600 text-white hover:bg-violet-700`.
- [ ] Un test de `frontend/src/design/ui/ui.test.tsx` vérifie qu'un `Button variante="plein"` porte `bg-violet-600` et
  pas `bg-violet-500`.
- [ ] Le diff ne modifie que `design/ui/Button.tsx` et des fichiers de test.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Aucun : une seule constante.
