---
id: ticket-1131
title: "Hand-made follow-ups of tickets 1117 and 1122"
type: chore
status: done
pr_number: null
priority: medium
agent: codeur
depends_on: ["ticket-1117", "ticket-1122"]
estimated_days: 0.5
created: 2026-12-24
---

# ticket-1131 — Suites à la main des tickets 1117 et 1122

## Objectif

Le hook `pre-push` et la CI jugent les chemins de fichiers comme la porte du
pipeline, et `projects/ide-core/CLAUDE.md` ne dit plus trois choses fausses.

## Contexte

- Le ticket-1117 a appris à la porte du pipeline à juger le chemin d'un
  fichier ajouté ou renommé, sans le recopier dans le refus. Sa section
  Risques laissait à faire à la main la même correction dans `verifier` de
  `scripts/hooks/pre-push`, que `scripts/termes_interdits_ci.py` réutilise :
  ce fichier est protégé en écriture pour les agents.
- `projects/ide-core/CLAUDE.md` (protégé lui aussi) annonce
  « quatre-vingt-dix tickets » (plus de mille depuis), FastAPI sur le port
  8000 (le `Makefile` sert 8100), et un `make install-hooks` à lancer
  « chaque clone/worktree » alors que, depuis le ticket-1122, les worktrees
  partagent le dossier `hooks` de leur dépôt. **Ce ticket autorise la
  modification de ce `CLAUDE.md`**, limitée à ces trois phrases.

## Solution proposée

1. `verifier` de `scripts/hooks/pre-push` juge les en-têtes `+++ b/<chemin>`
   et `rename to <chemin>`, et signale un chemin fautif par son rang
   (`file:#<rang>`) ; `_get_diff_lines` garde les lignes `rename to`.
2. Les trois phrases du `CLAUDE.md` sont corrigées.

## Critères d'acceptation

- [x] Un test de `backend/tests/test_hook_pre_push.py` vérifie qu'un fichier ajouté dont le chemin porte un terme donne la source `file:#1`
- [x] Un test du même fichier vérifie qu'un renommage pur (`rename to`) est jugé
- [x] Un test vérifie qu'un chemin propre au contenu fautif reste nommé `file:<chemin>`
- [x] `projects/ide-core/CLAUDE.md` annonce le port 8100 et ne dit plus « quatre-vingt-dix tickets »

## Dépendances

ticket-1117, ticket-1122.

## Estimation

Une demi-journée.

## Risques

Aucun : fait à la main, hors pipeline, parce que les deux fichiers sont
protégés en écriture.
