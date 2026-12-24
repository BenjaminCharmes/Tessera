---
id: ticket-1129
title: "Every cited file reaches the validator, even after large ones"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-24
---

# ticket-1129 — Chaque fichier cité atteint le validateur, même après de gros fichiers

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

Le même jour, le ticket 218 de Carrière citait quatre fichiers de
`backend/app/` puis trois fichiers de test : les quatre premiers ont épuisé
les 20 000 caractères (« non joints (budget épuisé) : backend/tests/test_pay.py,
backend/tests/test_notes.py, backend/tests/test_training.py »), et le
validateur a refusé trois tours un critère sur `test_notes.py` que le run
satisfaisait. Livré à la main (PR #268 de Carrière). Le défaut ne tient donc
pas aux verrous : tout fichier cité après de gros fichiers est perdu.

## Solution proposée

- Porter `CITED_FILES_MAX_CHARS` à 60 000 caractères : le diff relu en porte
  jusqu'à 120 000, la section des fichiers cités peut suivre.
- Chaque référence reçoit au plus sa part du budget restant (budget restant
  divisé par le nombre de références pas encore servies), pour qu'un gros
  fichier ou un gros diff de verrou ne prive pas les suivants. Un fichier
  plus court que sa part rend le reste aux suivants.

## Critères d'acceptation

- [ ] `CITED_FILES_MAX_CHARS` de `backend/src/tessera/services/verdicts/validator_cited_files.py` vaut 60 000
- [ ] `build_cited_files_section` du même fichier borne chaque entrée à une part du budget restant, calculée sur le nombre de références qui restent à servir
- [ ] Un test de `backend/tests/test_validator_cited_locks.py` cite `frontend/package-lock.json`, avec un diff plus long que `CITED_FILES_MAX_CHARS`, puis `backend/uv.lock` : la section contient une ligne de version ajoutée du diff de `backend/uv.lock`, et `backend/uv.lock` n'est pas dans `report.omitted`
- [ ] Un test du même fichier vérifie qu'un verrou cité seul garde tout le budget
- [ ] Un test de `backend/tests/` cite quatre fichiers de 20 000 caractères chacun puis un cinquième court : le cinquième est joint en entier et n'est pas dans `report.omitted`

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Le message du validateur grossit de 40 000 caractères au plus. Des fichiers
cités nombreux sont chacun tronqués : un critère doit rester ciblé, comme le
skill `new-ticket` le demande déjà.
