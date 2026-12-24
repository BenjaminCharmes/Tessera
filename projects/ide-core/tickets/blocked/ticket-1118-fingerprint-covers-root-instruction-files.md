---
agent: codeur
created: 2026-12-24
depends_on: []
estimated_days: 1
id: ticket-1118
pr_number: null
priority: high
status: blocked
title: The protected-file fingerprint covers the instruction files at the root of
  an ancestor repository
type: fix
---

# ticket-1118 — The protected-file fingerprint covers the instruction files at the root of an ancestor repository

## Objectif

Sous `git_root: ancestor`, un appel d'agent qui modifie le `CLAUDE.md`, le
`CLAUDE.local.md` ou le `.mcp.json` de la racine du dépôt met le run en
`blocked`, comme pour ceux du projet.

## Contexte

ADR-084 : un appel d'agent qui change un fichier protégé met le run en
`blocked`. L'empreinte (`backend/src/tessera/services/pipeline/pipeline_empreinte.py`)
est ce qui attrape les écritures que le garde de commande ne lit pas
(`sed -i`, heredoc donné à `python -`).

`_candidats_du_projet` (ligne 61) ne prend `_FICHIERS_DU_PROJET` que dans le
dossier du projet. Pour ide-core (`git_root: ancestor`), la racine d'écriture
est le dépôt entier, et son `CLAUDE.md` — la constitution `@`-importée dans
chaque session — n'est pas haché. `pipeline_ajouts.py` ne le rattrape pas : il
ne liste que les fichiers ajoutés, et ce `CLAUDE.md` est suivi.

Rejoué le 24/12 sur le dépôt : `motif_de_protection` refuse bien l'écriture de
`CLAUDE.md` à la racine, mais `empreinte()` hache 44 fichiers et `CLAUDE.md`
n'en fait pas partie, alors que `projects/ide-core/CLAUDE.md` et
`projects/ide-core/agents.json` y sont.

## Solution proposée

Quand `racine` diffère de `projet`, `_candidats_du_projet` ajoute aussi
`racine / nom` pour chaque nom de `_FICHIERS_DU_PROJET`. `motif_de_protection`
continue de décider ce qui est haché.

## Critères d'acceptation

- [ ] `backend/src/tessera/services/pipeline/pipeline_empreinte.py` : `_candidats_du_projet` ajoute `racine / nom` pour chaque nom de `_FICHIERS_DU_PROJET` quand `racine` n'est pas `projet`
- [ ] Un test nouveau de `backend/tests/test_empreinte_protegee.py` monte un dépôt où le projet déclare `git_root: ancestor` et vérifie que l'empreinte contient une clé `CLAUDE.md` pour le fichier de la racine
- [ ] Un test nouveau vérifie, dans la même disposition, que réécrire le `CLAUDE.md` de la racine entre deux appels à `empreinte` fait rendre `["CLAUDE.md"]` à `noms_changes`

## Ce que ça ne fait pas

- Il ne hache pas les `agents.json` et `CLAUDE.md` des projets voisins de
  `projects/` (ignorés par git, donc absents aussi de `pipeline_ajouts.py`) :
  des services et d'autres sessions les réécrivent pendant un run d'ide-core,
  et les hacher bloquerait des runs à tort. C'est une décision laissée au
  propriétaire.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

- Une session humaine qui édite le `CLAUDE.md` racine pendant un appel d'agent
  d'ide-core bloquera le run, comme elle le fait déjà pour
  `projects/ide-core/CLAUDE.md`.