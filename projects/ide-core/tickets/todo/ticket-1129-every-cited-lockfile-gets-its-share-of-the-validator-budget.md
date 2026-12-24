---
id: ticket-1129
title: "Every cited lockfile reaches the validator, even after a large one"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-24
---

# ticket-1129 — Chaque verrou cité atteint le validateur, même après un gros

## Objectif

Quand un critère cite deux verrous, le validateur reçoit le diff des deux,
même si le premier dépasse à lui seul le budget des fichiers cités.

## Contexte

Le ticket-1126 fait parvenir au validateur le vrai diff d'un verrou cité
(`_lockfile_entry` de `backend/src/tessera/services/verdicts/validator_cited_files.py`).
Mais `build_cited_files_section` consomme `CITED_FILES_MAX_CHARS`
(20 000 caractères) dans l'ordre des références : le 24/12, le ticket 074
de Habit Tracker citait `frontend/package-lock.json` (diff de 194 lignes,
tronqué) puis `backend/uv.lock`. Le journal dit « non joints (budget
épuisé) : node_modules/vite, backend/uv.lock, frontend/package.json », et le
validateur a refusé trois tours le critère sur `backend/uv.lock`, que le run
satisfaisait (`certifi` 2026.11.20, `opentelemetry-api` 1.46.2). La montée a
été livrée à la main (PR #103 de Habit Tracker).

## Solution proposée

Avant de remplir la section, compter les verrous cités ; chaque verrou reçoit
au plus sa part du budget restant (budget divisé par le nombre de verrous
cités pas encore servis), pour qu'un gros diff de verrou ne prive pas les
suivants. Les autres fichiers gardent le comportement actuel.

## Critères d'acceptation

- [ ] `build_cited_files_section` de `backend/src/tessera/services/verdicts/validator_cited_files.py` borne l'entrée d'un verrou à une part du budget restant, calculée sur le nombre de verrous cités qui restent à servir
- [ ] Un test de `backend/tests/test_validator_cited_locks.py` cite `frontend/package-lock.json`, avec un diff plus long que `CITED_FILES_MAX_CHARS`, puis `backend/uv.lock` : la section contient une ligne de version ajoutée du diff de `backend/uv.lock`, et `backend/uv.lock` n'est pas dans `report.omitted`
- [ ] Un test du même fichier vérifie qu'un verrou cité seul garde tout le budget

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Deux verrous se partagent 20 000 caractères : chacun peut être tronqué. Un
critère sur un verrou doit donc rester ciblé sur quelques paquets, comme le
skill `new-ticket` le demande déjà.
