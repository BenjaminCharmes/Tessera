---
id: ticket-1128
title: "The security audit does not call a lockfile package new unless its lines are added"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-24
---

# ticket-1128 — L'audit ne dit pas « nouveau » un paquet de verrou sans ligne ajoutée

## Objectif

L'audit sécurité ne bloque plus une montée de dépendances sur un paquet qui
était déjà dans le verrou avant le ticket.

## Contexte

Le 24/12, le ticket 116 de Freelance montait `certifi` et `opentelemetry-api`
dans `backend/uv.lock` : douze lignes changées, rien d'autre. L'audit l'a
bloqué en `CRITICAL` : « mcp 2.3.0 (new in this lockfile) depends on
httpx2 ». Or `mcp` 2.3.0 et `httpx2` étaient déjà dans le verrou de la base :
ils n'apparaissaient que dans les lignes de contexte, parce que
`opentelemetry-api` figure dans la liste des dépendances de `mcp`. `httpx2`
est le paquet du projet pydantic, exigé par le SDK officiel de MCP ; le
modèle ne le connaissait pas. La montée a été livrée à la main (PR #123 de
Freelance).

`agents/prompts/securite.md` dit déjà que les lignes de contexte ne bloquent
pas, mais aussi « en cas de doute, `introduced: true` » : sur un verrou, le
doute a gagné.

## Solution proposée

Ajouter à `agents/prompts/securite.md`, après le paragraphe « Périmètre
d'analyse », une règle propre aux verrous de dépendances (`uv.lock`,
`package-lock.json`, `pnpm-lock.yaml`, `poetry.lock`, `Cargo.lock`) :

- un paquet n'est nouveau que si ses lignes `name` et `version` sont des
  lignes ajoutées (`+`) ;
- un paquet dont le nom n'est pas connu du modèle n'est pas, à lui seul, une
  attaque de la chaîne d'approvisionnement : sans ligne ajoutée, il vaut
  `"introduced": false` ;
- la règle « en cas de doute, `introduced: true` » ne s'applique pas à ce cas.

## Critères d'acceptation

- [ ] `agents/prompts/securite.md` dit qu'un paquet d'un verrou n'est nouveau que si ses lignes `name` et `version` sont ajoutées (`+`)
- [ ] `agents/prompts/securite.md` dit qu'un nom de paquet inconnu, sans ligne ajoutée, vaut `"introduced": false`
- [ ] Un test de `backend/tests/` lit `agents/prompts/securite.md` et vérifie la présence de ces deux règles

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Un paquet réellement ajouté par le ticket reste jugé comme avant : la règle
ne touche que les paquets sans ligne ajoutée.
