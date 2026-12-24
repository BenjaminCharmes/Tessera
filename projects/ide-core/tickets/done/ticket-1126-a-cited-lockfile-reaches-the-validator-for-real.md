---
id: ticket-1126
title: "A cited lockfile reaches the validator as its real diff, not as the reviewed diff's one-line summary"
type: fix
status: done
pr_number: null
priority: critical
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-24
---

# ticket-1126 — Un verrou cité arrive vraiment au validateur, avec ses lignes

## Objectif

Qu'un ticket de montée de dépendances puisse être validé : le validateur doit
lire les versions qu'un critère cite dans un fichier de verrou.

## Contexte

Le ticket-1030 (20/11) joint au validateur le diff d'un verrou cité par un
critère, en le cherchant dans `code_produced`. Mais `code_produced` vient de
`diff_depuis_base`, qui résume chaque verrou en une ligne
(`<chemin>: lockfile modified, N lines added, M deleted`, ticket-272). Le
validateur ne trouve donc jamais les lignes : ses tests passaient sur un diff
complet, que le pipeline ne lui donne pas.

Le 24/12, repo-health 140 (`npm audit fix`, critères « le diff de
`frontend/package-lock.json` porte `ws` au-delà de 8.22.2 ») a été refusé
trois tours par le validateur, alors que le reviewer approuvait chaque tour et
que les versions étaient justes. Six autres tickets de dépendances attendaient
en file.

## Solution proposée

- `lockfiles.py` : `sections_des_verrous(diff)` rend les sections brutes des
  verrous d'un diff.
- `GitState.diff_des_verrous()` : ces sections, prises dans le diff brut
  depuis le point de divergence ; `diff_depuis_base` garde son résumé.
- `_capture_diff` pose `run.diff_verrous` (remis à zéro à chaque tour) ; une
  lecture ratée laisse le champ vide sans bloquer.
- `ValidatorService.validate(..., lock_diff=)` : la section des fichiers cités
  cherche les verrous dans `lock_diff` puis dans `code_produced`.
- L'audit sécurité et le reviewer gardent le résumé.

## Critères d'acceptation

- [x] `backend/tests/test_lock_diff_reaches_validator.py` : sur un vrai dépôt git, `_capture_diff` laisse le résumé dans le diff relu et pose les lignes du verrou dans `run.diff_verrous`
- [x] Le même fichier vérifie que le message du validateur contient la ligne `version` d'un verrou cité quand `code_produced` n'en porte que le résumé
- [x] `run.start_round` remet `diff_verrous` à vide
- [x] `tests/doubles_git.py` porte `diff_des_verrous`, et `tests/test_doubles_git.py` le liste

## Ce que ça ne fait pas

- L'audit sécurité ne lit toujours pas les verrous ligne à ligne.
- Le budget des fichiers cités (`CITED_FILES_MAX_CHARS`) borne toujours le
  diff d'un verrou très gros.

## Preuve réelle

Fait par la session après le redémarrage du backend : relancer repo-health 140
et voir le validateur citer les versions du verrou.
