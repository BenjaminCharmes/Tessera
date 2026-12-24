---
agent: codeur
created: 2026-12-24
depends_on: []
estimated_days: 1
id: ticket-1123
pr_number: null
priority: low
status: todo
title: Lift cross-spawn and minimatch out of their advisories in the frontend lockfile
type: chore
---

# ticket-1123 — Lift cross-spawn and minimatch out of their advisories in the frontend lockfile

## Objectif

`npm audit` ne signale plus rien dans `frontend/`.

## Contexte

`npm audit` du 24/12 sur `frontend/` relève deux avis, tous deux dans la
chaîne d'`eslint`, outil de développement :

- `cross-spawn` 7.0.6 (critique) : injection de commande et d'argument sous
  Windows, corrigée en 7.1.0 ; tiré par `eslint@10.16.0`, dont la plage
  `^7.0.6` admet 7.1.2 ;
- `minimatch` 11.0.9 (faible) : contournement de cache, corrigé après 11.0.9 ;
  tiré par `eslint` et `@typescript-eslint/typescript-estree`, dont la plage
  `^11.0.5` admet les versions suivantes.

`npm audit` indique un correctif disponible pour les deux, sans changement de
version majeure. Côté Python, `pip-audit` sur les dépendances figées de
`backend/uv.lock` ne relève rien.

## Solution proposée

Mettre à jour ces deux paquets transitifs dans `frontend/package-lock.json`
(`npm audit fix`, ou `npm update cross-spawn minimatch`), sans toucher
`frontend/package.json`.

## Critères d'acceptation

- [ ] Le diff de `frontend/package-lock.json` porte `node_modules/cross-spawn` en version 7.1.0 ou plus, sous 8
- [ ] Le diff de `frontend/package-lock.json` porte `node_modules/minimatch` en version 11.0.10 ou plus, sous 12
- [ ] Le diff ne modifie pas `frontend/package.json`

## Ce que ça ne fait pas

- Il ne monte aucune dépendance directe.

## Dépendances

Aucune.

## Estimation

Une heure.

## Risques

- Une mise à jour plus large du verrou (`npm update` sans argument) ferait
  bouger d'autres paquets : s'en tenir aux deux nommés.
