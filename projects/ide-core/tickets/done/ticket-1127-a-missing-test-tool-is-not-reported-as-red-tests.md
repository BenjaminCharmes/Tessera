---
id: ticket-1127
title: "A missing test tool is reported as an environment fault, not as red tests"
type: fix
status: done
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-24
---

# ticket-1127 — Un outil de test absent n'est pas rapporté comme des tests rouges

## Objectif

Quand pytest, mypy ou ruff ne démarre pas faute d'être installé, le retour
fait au codeur le dit en premier, pour qu'il ne cherche pas un défaut dans
son diff.

## Contexte

Signalé par le codeur du ticket-1118, tour 2. Le 24/12, le venv du backend a
été resynchronisé sans l'extra `dev` lors d'un redémarrage fait à la main :
pytest, ruff et mypy avaient disparu. `scripts/verifier.py` rapportait
« pytest 0 s » avec « No module named pytest », et le ticket-1118 s'est
bloqué trois tours sur un échec qu'aucune correction de code ne pouvait
lever. La cause est réparée (venv resynchronisé avec `--extra dev`, consigne
notée pour les redémarrages) ; reste le retour trompeur.

`scripts/verifier.py` est le script que lance `test_command` : il se refuse
en écriture aux agents (ADR-027, ADR-072). Ce ticket est fait à la main.

## Solution

`_run_chain` passe l'extrait d'un échec par `_signaler_outil_absent`, qui le
préfixe d'une phrase « Outil introuvable : … » quand la sortie porte
`No module named` pour pytest, mypy, ruff ou xdist.

## Critères d'acceptation

- [x] `scripts/verifier.py` définit `_signaler_outil_absent`, appelée par `_run_chain` sur l'extrait d'un échec
- [x] `backend/tests/test_verifier.py` vérifie qu'une sortie « No module named pytest » donne un extrait qui commence par « Outil introuvable » et cite `uv sync --extra dev`
- [x] `backend/tests/test_verifier.py` vérifie qu'un échec ordinaire garde son extrait tel quel

## Ce que ça ne fait pas

- Ne resynchronise pas l'environnement : un script de test qui installerait
  des paquets serait une porte d'écriture de plus.
- Ne reconnaît pas un outil absent côté frontend (`tsc`, `eslint`, `vitest`).
