---
id: ticket-1094
title: "Frequent controls are at least 24 px tall: project picker, ticket filters, status selects, agent and run lines, period buttons"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: ["ticket-1093"]
estimated_days: 1
created: 2026-12-04
---

# ticket-1094 — Des cibles d'au moins 24 px

## Objectif
Que les contrôles qu'on vise plusieurs fois par jour aient au moins 24 px de haut (WCAG 2.2,
2.5.8), sans toucher à la densité du texte (corps à 13 px, charte du 14/10). Audit du
02/12, C3 ; recommandation de la décision 3, que ce ticket applique.

## Contexte
Mesures de l'audit du 02/12 (boîte de chaque contrôle à 1 536 px), toujours vraies dans le
code du 04/12 :
- sélecteur de projet de la colonne, 255×20 (`frontend/src/components/Sidebar/SelecteurDeProjet.tsx`) ;
- recherche des tickets 20 px et sélecteurs Type, Priorité, Agent, Tri à 22 px
  (`frontend/src/components/Sidebar/BarreDeFiltres.tsx`) ;
- sélecteur de statut d'une carte 58×20 et lien de PR 18 px (`frontend/src/components/Sidebar/TicketCard.tsx`) ;
- lignes d'agents à 16 px (`frontend/src/components/Sidebar/AgentList.tsx`) ;
- lignes de runs à 16 px (`frontend/src/components/Sidebar/RunHistory.tsx`) ;
- « 7 j / 30 j / 90 j » et « Ce projet / Tous les projets » à 20 px (`frontend/src/components/Sidebar/PanneauUsage.tsx`) ;
- « Afficher plus » à 16 px (`frontend/src/components/StatsView/RecentRunsCard.tsx`) ;
- case « Partir des issues GitHub… » 13×13 (`frontend/src/components/Sidebar/BandeAutonome.tsx`) ;
- interrupteurs de lumière du Bureau 5×24 (`frontend/src/components/BureauView/BoutonLumiere.tsx`).

## Solution proposée
Donner à chacun une hauteur minimale de 24 px (`min-h-6`) ; pour la case à cocher, rendre
cliquable tout son libellé sur 24 px ; pour l'interrupteur de lumière, une zone de clic
d'au moins 24×24 autour du trait dessiné (le dessin ne change pas). Pas de changement de
taille de police.

## Critères d'acceptation
- [ ] Le diff donne `min-h-6` (ou `h-6` et plus) aux contrôles cités dans `SelecteurDeProjet.tsx`, `BarreDeFiltres.tsx`, `TicketCard.tsx`, `AgentList.tsx`, `RunHistory.tsx`, `PanneauUsage.tsx` et `RecentRunsCard.tsx`
- [ ] Dans `BandeAutonome.tsx`, la case et son texte sont dans un même `label` qui porte `min-h-6`
- [ ] Dans `BoutonLumiere.tsx`, l'élément cliquable porte une largeur et une hauteur minimales de 24 px (`min-w-6 min-h-6` ou équivalent)
- [ ] Le diff ne change aucune classe de taille de texte (`text-*`) dans ces fichiers
- [ ] Les tests existants de ces composants passent sans changement de leurs assertions

## Ce que ça ne fait pas
Ne vise pas 44 px (cockpit de bureau, souris). Ne touche pas aux cartes de projet ni aux
puces de filtre (déjà `min-h-6`). Les mesures après la file se refont à la main.
