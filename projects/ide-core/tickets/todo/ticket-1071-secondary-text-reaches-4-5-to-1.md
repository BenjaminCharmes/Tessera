---
id: ticket-1071
title: "Secondary text reaches 4.5:1 on the cockpit surfaces"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-02
---

# ticket-1071 — Le texte secondaire atteint 4,5:1 sur les surfaces du cockpit

## Objectif

Que chaque texte du cockpit se lise à 4,5:1 au moins (WCAG 1.4.3), en ramenant le texte secondaire au rôle
« texte-doux » de la charte.

## Contexte

Audit d'interface du 02/12 (règle 05 de `design/regles/regles-ui.md`). Contraste mesuré dans la page sur douze
écrans à 1 536 px (couleurs oklch de Tailwind v4 ramenées en sRGB) :
- `text-zinc-500` (#71717b) sur zinc-900 : **3,67:1** — catégories et liens des cartes de projet, titres de
  groupe du rail (« Pilotage »), compteurs, légendes des tuiles de Statistiques, horaires des Rituels ;
- `text-zinc-600` (#52525c) sur zinc-900 : **2,29:1** — identifiants de ticket des cartes (« ticket-1068 »),
  compteurs de catégorie (« (3) ») ;
- `text-zinc-700` (#3f3f47) : **1,70:1** — tiret des colonnes vides du tableau.

La charte `projects/ide-core/memory/design.md` ne connaît que deux teintes de texte : « texte » zinc-200 et
« texte-doux » zinc-400 (#9f9fa9, environ 7:1 sur zinc-900, 5,9:1 sur zinc-800). zinc-500, 600 et 700 en texte
sont hors charte. Le code en compte environ 220 usages (`text-zinc-500` : 184, `text-zinc-600` : 35,
`text-zinc-700` : 3), plus les textes indicatifs `placeholder:text-zinc-500` / `placeholder:text-zinc-600` /
`placeholder-zinc-600`. Aucun test ne cite ces classes.

## Solution proposée

- Remplacer mécaniquement, dans `frontend/src/**/*.ts(x)` hors tests, `text-zinc-500`, `text-zinc-600` et
  `text-zinc-700` par `text-zinc-400`, et les textes indicatifs en `zinc-500`/`zinc-600` par
  `placeholder:text-zinc-400`. Les variantes d'état (`hover:text-…`, `disabled:…`) ne changent pas.
- Verrouiller dans `frontend/src/design/coherence.test.ts` : un test échoue si un fichier `.ts` ou `.tsx` hors
  tests contient l'une des classes retirées.
- Un texte qui doit rester plus discret que zinc-400 se hiérarchise par la taille ou la graisse (règle 02), pas
  par une teinte sous le seuil.

## Critères d'acceptation

- [ ] `frontend/src/design/coherence.test.ts` contient un test qui parcourt les `.ts` et `.tsx` de `src/` hors
  `*.test.*` et échoue sur `text-zinc-500`, `text-zinc-600`, `text-zinc-700`, `placeholder:text-zinc-500`,
  `placeholder:text-zinc-600` ou `placeholder-zinc-600` (sans préfixe de variante comme `hover:`).
- [ ] Le diff remplace ces classes par `text-zinc-400` (ou `placeholder:text-zinc-400`) dans les fichiers qui les
  portaient, dont `components/Sidebar/TicketCard.tsx`, `components/Sidebar/NavRail.tsx` et
  `components/ProjetsView/` .
- [ ] Le diff ne touche ni aux classes `bg-zinc-*`, `border-zinc-*` ni `ring-zinc-*`.
- [ ] Le diff ne modifie aucun fichier sous `backend/`.

## Dépendances

Aucune. Diff étendu mais mécanique : le lancer seul en tête de file ou après les tickets qui touchent les mêmes
composants (1067, 1068), pour limiter les conflits de rebase.

## Estimation

Une journée.

## Risques

Le texte secondaire se rapproche du texte principal : la hiérarchie passe alors par la taille et la graisse,
déjà différentes dans la plupart des cas (`text-micro`, `text-mini`).
