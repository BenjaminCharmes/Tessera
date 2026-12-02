---
id: ticket-1076
title: "Frequent click targets reach 24 px in height"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-02
---

# ticket-1076 — Les cibles fréquentes atteignent 24 px de haut

## Objectif

Que les contrôles qu'on clique le plus souvent dans le cockpit fassent au moins 24 px de haut (WCAG 2.5.8, règle 03
de `design/regles/regles-ui.md`), sans changer la densité du reste.

## Contexte

Audit d'interface du 02/12, décision de Benjamin (« densité ») : garder le corps à 13 px, porter à 24 px les cibles
fréquentes. Mesuré à 1 536 px :
- puces de filtre `design/ui/PuceFiltre.tsx` (catégories de Projets, filtres de « Tous les runs ») : 18 px ;
- listes déroulantes de filtres de la colonne Tickets (`CHAMP` de `components/Sidebar/BarreDeFiltres.tsx`) : 22 px ;
- sélecteur de statut d'une carte (`components/Sidebar/TicketCard.tsx`, `aria-label` « Statut de … ») : 20 px ;
- nom d'un agent dans la liste (`components/Sidebar/AgentList.tsx`, bouton qui ouvre sa fiche) : 16 px.

## Solution proposée

Ajouter `min-h-6` (24 px) à ces quatre contrôles, en gardant leur taille de texte ; ajuster le remplissage
vertical si le texte n'est plus centré (`inline-flex items-center` pour les puces).

## Critères d'acceptation

- [ ] La classe du bouton de `design/ui/PuceFiltre.tsx` contient `min-h-6`.
- [ ] La constante `CHAMP` de `components/Sidebar/BarreDeFiltres.tsx` contient `min-h-6`.
- [ ] Le `select` « Statut de … » de `components/Sidebar/TicketCard.tsx` porte `min-h-6`.
- [ ] Le bouton qui porte le nom de l'agent dans `components/Sidebar/AgentList.tsx` porte `min-h-6`.
- [ ] Le diff ne modifie aucun fichier sous `backend/`.

## Dépendances

Aucune. À lancer après ticket-1075 (mêmes fichiers).

## Estimation

Une demi-journée.

## Risques

La carte de ticket et la liste des agents grandissent de quelques pixels par ligne.
