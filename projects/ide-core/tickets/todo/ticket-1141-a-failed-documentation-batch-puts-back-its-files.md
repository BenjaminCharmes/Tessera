---
id: ticket-1141
title: "A documentation batch that fails puts back the files it had already written"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-27
---

# ticket-1141 — Un lot de documentation en échec remet les fichiers qu'il avait écrits

## Objectif

Qu'un lot de documentation qui lève une exception ne laisse aucun fichier suivi modifié, pour que la livraison d'un run approuvé ne bute plus sur un arbre sale.

## Contexte

Le 27/12, le PC s'est mis en veille pendant le lot de documentation de fin de file de Finances (ticket-123). Au réveil, `duree_max` a levé « durée maximale dépassée (900 s) ». `documenter_le_run` (`backend/src/tessera/services/pipeline/pipeline_documentation.py`) a appelé `_echec`, qui journalise et émet `documentation_failed`, puis rend la main. Mais le documenteur avait déjà modifié `docs/architecture.md` et `docs/hebergement.md` : ces fichiers sont restés non commités. La livraison qui a suivi a voulu se rebaser sur `origin/main`, qui avait bougé, et git a refusé (« You have unstaged changes »). Le run, approuvé par les tests, l'audit, le reviewer et le validateur, a fini `blocked`, et il a fallu le livrer à la main.

La docstring de `documenter_le_run` dit déjà le principe (« A failure does not break the run ») et `_commiter` dit que « the tree must stay clean before delivery » ; seul le chemin d'échec ne le tient pas.

## Solution proposée

- Avant d'appeler `orch._documenter()`, relever les fichiers suivis déjà modifiés (`GitWorkspace.dirty_files()`, `backend/src/tessera/services/git_workspace/etat.py`).
- Dans le chemin d'échec, remettre à leur état de `HEAD` les fichiers suivis devenus modifiés pendant le lot (et seulement eux : un fichier déjà modifié avant le lot n'est pas touché). Une nouvelle méthode de `GitWorkspace`, par exemple `restaurer_chemins(chemins)`, lance `git restore --source=HEAD --staged --worktree -- <chemins>`.
- L'événement `documentation_failed` porte, en plus de `error`, le nombre de fichiers remis (`fichiers_remis`).
- Si la remise elle-même échoue, l'erreur s'ajoute au journal (`documentation_remise_echouee`) sans lever : la livraison refusera alors l'arbre comme aujourd'hui, ce qui reste un échec fermé.

## Critères d'acceptation

- [ ] Un test de `backend/tests/test_documentation_apres_run.py` donne un documenteur double qui modifie un fichier suivi puis lève une exception ; après `documenter_le_run`, `GitWorkspace.is_clean()` rend `True` et le fichier a retrouvé son contenu de `HEAD`
- [ ] Un test vérifie qu'un fichier suivi déjà modifié avant le lot garde sa modification après un lot en échec
- [ ] Un test vérifie que l'événement `documentation_failed` porte `fichiers_remis` égal au nombre de fichiers remis
- [ ] Un test vérifie qu'un lot réussi garde son comportement : ses fichiers sont commités par `_commiter`, rien n'est remis
- [ ] Un test de `GitWorkspace` vérifie que la nouvelle méthode de remise ne touche que les chemins qu'on lui donne
- [ ] Le diff ne modifie ni `backend/src/tessera/services/providers/duree_max.py` ni la durée maximale du documenteur

## Ce que ça ne fait pas

- Pas de reprise du lot : une documentation en échec reste à refaire au lot suivant, comme aujourd'hui.
- Pas de suppression de fichiers non suivis créés par le lot : ils ne bloquent pas un rebase et peuvent appartenir à l'utilisateur.

## Dépendances

Aucune.

## Estimation

Une journée.

## Risques

Remettre un fichier que l'utilisateur modifiait pendant la file : écarté par le relevé d'avant le lot, qui exclut tout fichier déjà modifié.
