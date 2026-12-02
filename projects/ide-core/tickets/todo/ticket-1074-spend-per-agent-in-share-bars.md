---
id: ticket-1074
title: "Spend per agent shown as share bars instead of a four-slice donut"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-02
---

# ticket-1074 — La dépense par agent en barres de parts, plus en anneau à quatre parts

## Objectif

Que la carte « Dépense par agent » des Statistiques se lise par longueurs, comme ses voisines, et non par
angles d'un anneau à quatre parts.

## Contexte

Audit d'interface du 02/12 (règle 13 de `design/regles/regles-ui.md`, décidée le 01/12 : « camembert ou donut :
seulement 2 ou 3 parts d'un tout » ; on juge mieux les longueurs que les angles). `components/StatsView/index.tsx`
rend la carte « Dépense par agent » avec `Donut` : codeur, reviewer, securite et « autres », quatre parts.
Les cartes voisines « Dépense par projet », « Dépense par modèle » et « Durée moyenne d'un appel » utilisent
déjà `ShareBars` (`design/charts/ShareBars.tsx`), en une seule teinte `data-1` (ADR-047).

## Solution proposée

Remplacer `Donut` par `ShareBars` dans la carte « Dépense par agent » (`rows` : clé de l'agent, coût, détail
« N appels » si la donnée est là ; `format={formatUsd}` ; même texte vide). Le composant `Donut` reste dans
`design/charts/` pour un éventuel tout à deux ou trois parts, avec ses tests.

## Critères d'acceptation

- [ ] `components/StatsView/index.tsx` n'importe plus `Donut`, et la carte « Dépense par agent » rend `ShareBars`
  avec `format={formatUsd}` et le texte vide « Aucun appel d'agent. ».
- [ ] Un test des Statistiques vérifie que la carte « Dépense par agent » affiche une ligne par agent de
  `per_agent` (par exemple les noms « codeur » et « reviewer ») et plus la légende « au total » de l'anneau.
- [ ] `design/charts/Donut.tsx` et ses tests de `design/charts/charts.test.tsx` ne sont pas modifiés.
- [ ] Le diff ne modifie aucun fichier sous `backend/`.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Aucun : composant existant, même donnée.
