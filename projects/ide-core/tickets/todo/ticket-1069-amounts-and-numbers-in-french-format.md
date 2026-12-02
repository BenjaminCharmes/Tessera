---
id: ticket-1069
title: "Amounts and numbers in French format through one formatter"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-02
---

# ticket-1069 — Montants et nombres au format français, par un seul formateur

## Objectif

Que chaque coût et chaque nombre décimal du cockpit s'écrive au format français (« 0,42 $ », « 10,3 M »), par
`Intl` en `fr-FR`, depuis `lib/format.ts`.

## Contexte

Audit d'interface du 02/12 (règle 10 de `design/regles/regles-ui.md`, décidée par Benjamin le 01/12 :
« tout passe par `Intl` en `fr-FR`, espace insécable avant l'unité »). Le même coût s'écrit aujourd'hui de
quatre façons :
- « $0.50 » : `formatCout` de `lib/format.ts` (Historique, détail du run), `components/AgentDetail/chiffres.ts`,
  `components/Sidebar/PlafondsDeDepense.tsx` (« $15.00 »), `components/Sidebar/RunHistory.tsx` (quatre décimales) ;
- « 0.42 $ » : `formatUsd` de `lib/format.ts` (Statistiques), `components/AgentPanel/TicketActivity.tsx`,
  `components/ChatPanel/index.tsx`, `components/Editor/TicketRuns.tsx` ;
- « 0,50 $ » : `lib/budget.ts` et `components/EnCoursView/lignesDeTessera.ts`, qui remplacent le point à la main.

`lib/format.ts` note que le choix de notation attendait Benjamin (ticket-681) : la règle 10 le tranche.
Les grands nombres de `design/charts/palette.ts` s'écrivent « 10.3 M » ; la moyenne des tours de
`components/StatsView/QualityCard.tsx` « 1.5 ».

En passant : `PlafondsDeDepense.tsx` affiche `llm_max_budget_usd` sous le libellé « Global », alors que ce
plafond borne **un appel** (`backend/src/tessera/config.py`, et le panneau Réglages dit « Plafond de dépense
d'un appel »).

## Solution proposée

- `formatUsd` de `lib/format.ts` passe par `Intl.NumberFormat("fr-FR", { minimumFractionDigits: 2,
  maximumFractionDigits: 2 })` et ajoute « \u00a0$ » ; il garde le tiret pour une valeur négative ou non finie.
  `formatCout` disparaît, ses appelants prennent `formatUsd` (le tiret à zéro de l'Historique reste : un
  paramètre ou une petite fonction voisine dans le même module).
- Les sites listés ci-dessus appellent `formatUsd` au lieu de `toFixed`.
- `formatCount` de `palette.ts` et la moyenne de `QualityCard.tsx` passent par `Intl` en `fr-FR`.
- `PlafondsDeDepense.tsx` : « Par appel » au lieu de « Global ».

## Critères d'acceptation

- [ ] `lib/format.ts` n'exporte plus `formatCout`, et `formatUsd` construit son nombre avec
  `Intl.NumberFormat("fr-FR"` ; `format.test.ts` vérifie que `formatUsd(0.5)` vaut `"0,50\u00a0$"` et
  `formatUsd(1234.5)` vaut un texte qui commence par `"1"`, contient `"234,50"` et finit par `"\u00a0$"`.
- [ ] Le diff retire tout `toFixed` portant sur un coût de `components/AgentDetail/chiffres.ts`,
  `components/Sidebar/PlafondsDeDepense.tsx`, `components/Sidebar/RunHistory.tsx`,
  `components/AgentPanel/TicketActivity.tsx`, `components/ChatPanel/index.tsx`, `components/Editor/TicketRuns.tsx`,
  `components/EnCoursView/lignesDeTessera.ts` et `lib/budget.ts`, au profit de `formatUsd`.
- [ ] `formatCount(10_300_000)` de `design/charts/palette.ts` rend un texte qui contient `"10,3"` ; un test de
  `design/charts/charts.test.tsx` le vérifie.
- [ ] `components/StatsView/QualityCard.tsx` affiche la moyenne des tours avec une virgule décimale (par `Intl` en
  `fr-FR`).
- [ ] `PlafondsDeDepense.tsx` affiche « Par appel » pour `llm_max_budget_usd` ; le mot « Global » n'y figure plus.
- [ ] Le diff ne modifie aucun fichier sous `backend/`.

## Dépendances

Aucune.

## Estimation

Une journée.

## Risques

Beaucoup de tests comparent des chaînes « $0.42 » : les mettre à jour vers le nouveau format, sans en retirer.
L'espace insécable (`\u00a0`) se compare mal à l'œil : l'écrire en échappement dans les tests.
