---
id: ticket-1135
title: "The recent runs endpoint test dates its run from today and no longer ages"
type: test
status: done
pr_number: null
priority: high
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-26
---

# ticket-1135 — Le test de la route des runs récents ne vieillit plus

## Objectif

Rendre `test_endpoint_passes_limit_and_search_and_bounds_the_limit` indépendant de la date du jour.

## Contexte

Le 26/12/2026, la CI de la release #1399 est rouge sur ce seul test (6 953 autres passent). Il insère un run daté du 27/09/2026 puis appelle `/api/v1/usage/recent-runs` avec `days=90` : la route lit la vraie date du jour, et ce jour-là le run est sorti de la fenêtre. Le code n'a pas changé ; `develop` est rouge aussi.

## Solution proposée

`_run` accepte un `started_at` explicite ; le test de la route date son run de la veille. Les trois tests de `recent_runs`, qui passent `today=TODAY`, gardent leurs dates fixes.

## Critères d'acceptation

- [x] `backend/tests/test_recent_runs_search.py` date le run du test de la route de la veille, calculée à l'exécution.
- [x] Les trois autres tests du fichier gardent `TODAY` et leurs dates fixes.
- [x] Le diff ne modifie aucun fichier sous `backend/src/`.

## Ce que ça ne fait pas

Ne cherche pas d'autres tests datés en dur : celui-ci est le seul que la CI a fait tomber.

## Dépendances

Aucune.

## Estimation

Une heure. Fait à la main.

## Risques

Aucun.
