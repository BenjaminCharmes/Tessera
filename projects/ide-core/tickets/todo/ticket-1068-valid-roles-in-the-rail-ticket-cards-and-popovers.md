---
id: ticket-1068
title: "Valid ARIA roles in the nav rail, ticket cards and rail popovers"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: ["ticket-1067"]
estimated_days: 1
created: 2026-12-02
---

# ticket-1068 — Des rôles valides dans le rail, les cartes de ticket et les popovers du rail

## Objectif

Que le rail, les cartes de ticket et les deux popovers du rail (Réglages, Notifications) annoncent des rôles
justes et que le focus y entre et en sorte comme on l'attend au clavier.

## Contexte

Audit d'interface du 02/12, axe-core sur chaque écran du cockpit (règle 09 de `design/regles/regles-ui.md`) :
- `aria-required-parent` (10 nœuds) et `aria-required-children` sur chaque écran : `NavRail.tsx` déclare le
  `nav` en `role="tablist"`, mais chaque `role="tab"` est dans un `<li>` d'un `<ul>` : la structure d'onglets
  est cassée. Ce sont des destinations de navigation, pas des onglets : rien n'y est un `tabpanel`.
- `nested-interactive` sur Tickets : `components/Sidebar/TicketCard.tsx` est un `div role="button"` qui contient
  un `<select>` de statut et des boutons d'action.
- `BoutonReglages.tsx` et `Cloche.tsx` ouvrent un `role="dialog"` ; Échap le ferme (`useFermetureAuDehors.ts`),
  mais le focus n'y entre pas à l'ouverture et ne revient pas au bouton à la fermeture.

## Solution proposée

- `NavRail.tsx` : `<nav aria-label="Navigation principale">` sans `role="tablist"` ni `aria-orientation` ; chaque
  destination reste un `<button>` dans son `<li>`, sans `role="tab"` ni `aria-selected`, avec
  `aria-current="page"` sur l'active (déjà présent).
- `TicketCard.tsx` : la racine perd `role="button"`, `tabIndex` et `aria-pressed` ; la sélection passe par un
  `<button>` qui porte le titre du ticket (étiré sur la carte par un pseudo-élément si besoin) et
  `aria-pressed`. Le `select` et les boutons d'action restent frères de ce bouton, pas descendants.
- `useFermetureAuDehors.ts` (ou les deux composants) : à l'ouverture, le focus va au premier élément
  focalisable du dialogue ; à la fermeture par Échap, il revient au bouton qui l'a ouvert.
- Adapter les tests qui cherchent `getAllByRole("tab")` dans le rail (`NavRail.test.tsx`, `App.test.tsx`) : ils
  cherchent désormais les boutons du `nav`. Les onglets de la cloche (`role="tab"` dans son propre `tablist`)
  ne changent pas.

## Critères d'acceptation

- [ ] Dans `NavRail.tsx`, le `nav` n'a plus `role="tablist"` et aucune destination n'a `role="tab"` ni
  `aria-selected` ; la destination active garde `aria-current="page"`. `NavRail.test.tsx` vérifie qu'il y a
  dix boutons dans le `nav` et qu'un seul porte `aria-current="page"`.
- [ ] La racine de `TicketCard.tsx` n'a plus `role="button"` ; un `<button>` qui contient le titre du ticket porte
  `aria-pressed` et appelle `onSelect` au clic. Un test de `TicketCard.test.tsx` vérifie que ce bouton ne contient
  ni le `select` de statut ni un autre `button`.
- [ ] Un test de `BoutonReglages.test.tsx` vérifie qu'après un clic sur « Réglages », le focus est dans le
  dialogue « Réglages globaux », et qu'après Échap il est revenu sur le bouton « Réglages ».
- [ ] Un test de `Cloche.test.tsx` vérifie la même chose pour le dialogue « Notifications ».
- [ ] Le diff ne modifie aucun fichier sous `backend/`.

## Dépendances

ticket-1067 (même fichier `NavRail.tsx`).

## Estimation

Une journée.

## Risques

Le glisser-déposer de `TicketCard` (`draggable`) doit rester sur la racine de la carte.
