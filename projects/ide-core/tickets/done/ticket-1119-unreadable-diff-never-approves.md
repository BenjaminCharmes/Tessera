---
agent: codeur
created: 2026-12-24
depends_on: []
estimated_days: 1
id: ticket-1119
pr_number: null
priority: high
status: done
title: A round whose diff could not be read is never approved, even with an artifact
  change
type: fix
---

# ticket-1119 — A round whose diff could not be read is never approved, even with an artifact change

## Objectif

Un tour dont le diff git n'a pas pu être lu ne s'approuve jamais, même quand
l'agent a aussi modifié un artefact (`memory/`, `tickets/`).

## Contexte

`lire_le_diff` (`backend/src/tessera/services/pipeline/pipeline_diff.py`,
ligne 21) rend `""` quand `diff_depuis_base` lève `GitWorkspaceError` — « un
diff inconnu vaut un diff vide ». `_capture_diff`
(`backend/src/tessera/services/pipeline/pipeline_production.py`, ligne 263)
pose alors `diff_vide`, et l'audit, le reviewer et le validateur reçoivent la
prose du codeur à la place du code. `rien_produit`
(`backend/src/tessera/services/pipeline/pipeline_run.py`, ligne 104) vaut
`diff_vide and not artefacts_produits` : dès qu'un artefact a bougé, le tour
s'approuve (`orchestrator.py`, ligne 501), et le commit du run embarque le code
que personne n'a lu.

Un diff illisible n'a rien d'exotique : `diff_depuis_base` commence par
`git add -A -N`, qui échoue sur un `index.lock` tenu par un autre processus,
ce qui arrive dans le checkout d'ide-core qu'une session humaine partage.

Rejoué le 24/12 avec les doubles de `tests/test_orchestrator.py` :
`_FailingDiffGit` et `_ArtifactWritingRunner` (qui écrit
`memory/decisions.md`) donnent un run **approuvé**. Le test existant
`test_diff_failure_prevents_approval` ne couvre que le cas sans artefact.

## Solution proposée

`lire_le_diff` rend `None` quand le diff est illisible. `_capture_diff` pose
un nouveau drapeau `run.diff_illisible` et continue avec `""`.
`rien_produit` devient vrai dès que `diff_illisible` l'est. L'orchestrateur
n'a pas à changer : il refuse déjà un tour où `rien_produit` est vrai.

## Critères d'acceptation

- [ ] `backend/src/tessera/services/pipeline/pipeline_diff.py` : `lire_le_diff` rend `None`, et non `""`, quand `diff_depuis_base` lève `GitWorkspaceError`
- [ ] `backend/src/tessera/services/pipeline/pipeline_run.py` : `PipelineRun` porte `diff_illisible: bool`, remis à `False` par `start_round`, et `rien_produit` vaut vrai quand `diff_illisible` est vrai
- [ ] `backend/src/tessera/services/pipeline/pipeline_production.py` : `_capture_diff` pose `run.diff_illisible` à vrai quand `lire_le_diff` rend `None`
- [ ] Un test nouveau de `backend/tests/test_orchestrator_diff_vide.py` vérifie qu'avec `_FailingDiffGit` et `_ArtifactWritingRunner`, un run approuvé par le reviewer et le validateur n'est pas approuvé

## Ce que ça ne fait pas

- Il ne relance pas la lecture du diff.
- Il ne change pas le cas d'un diff réellement vide avec un artefact (run
  `design`) : `test_empty_git_diff_with_an_artifact_change_is_approved` reste
  vrai.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

- `pipeline_production.py` compte 296 lignes pour un plafond de 300, et
  `orchestrator.py` est à son plafond de 612 (`test_longueur_des_fichiers.py`) :
  ne pas toucher `orchestrator.py`, et garder l'ajout dans `_capture_diff` à
  deux ou trois lignes.
- Le retour envoyé au codeur reste `_FEEDBACK_DIFF_VIDE` ; il parle d'un diff
  vide, ce qui est inexact mais sans conséquence sur le verdict.